#!/usr/bin/env python3
"""Evaluate multi-hop QA predictions with additional position-aware metrics.

This script extends the standard QA evaluation to analyze how model performance
varies based on the positions of gold contexts in multi-hop reasoning tasks.

Usage:
```
python -u ./scripts/evaluate_multihop_qa_responses.py \
    --input-path predictions.jsonl.gz \
    --output-path evaluation_results.jsonl.gz \
    --analyze-by-position
```
"""
import argparse
import json
import logging
import statistics
import sys
from collections import defaultdict
from copy import deepcopy
from typing import List, Dict, Any

from tqdm import tqdm
from xopen import xopen

from lost_in_the_middle.metrics import best_subspan_em

logger = logging.getLogger(__name__)

METRICS = [
    (best_subspan_em, "best_subspan_em"),
]


def calculate_position_metrics(gold_positions: List[int], num_total: int) -> dict:
    """Calculate metrics about gold context positions.

    Args:
        gold_positions: List of positions where gold contexts are located
        num_total: Total number of contexts

    Returns:
        Dictionary with position-related metrics
    """
    if not gold_positions:
        return {}

    sorted_positions = sorted(gold_positions)

    # Calculate distances between consecutive gold contexts
    inter_gold_distances = []
    if len(sorted_positions) > 1:
        for i in range(len(sorted_positions) - 1):
            inter_gold_distances.append(sorted_positions[i + 1] - sorted_positions[i])

    # Calculate distance from edges
    distance_from_start = sorted_positions[0]
    distance_from_end = num_total - 1 - sorted_positions[-1]

    # Calculate normalized positions (0 = start, 1 = end)
    normalized_positions = [pos / (num_total - 1) for pos in sorted_positions]

    # Determine if gold contexts are clustered or distributed
    if len(sorted_positions) > 1:
        max_gap = max(inter_gold_distances)
        min_gap = min(inter_gold_distances)
        avg_gap = statistics.mean(inter_gold_distances)
    else:
        max_gap = min_gap = avg_gap = None

    # Categorize position pattern
    if len(sorted_positions) == 1:
        if sorted_positions[0] < num_total * 0.25:
            pattern = "single_start"
        elif sorted_positions[0] > num_total * 0.75:
            pattern = "single_end"
        else:
            pattern = "single_middle"
    else:
        # Check if all are at start
        if all(pos < num_total * 0.33 for pos in sorted_positions):
            pattern = "clustered_start"
        # Check if all are at end
        elif all(pos > num_total * 0.67 for pos in sorted_positions):
            pattern = "clustered_end"
        # Check if all are in middle
        elif all(num_total * 0.33 < pos < num_total * 0.67 for pos in sorted_positions):
            pattern = "clustered_middle"
        # Check if evenly distributed
        elif avg_gap and max_gap - min_gap < num_total * 0.2:
            pattern = "evenly_distributed"
        else:
            pattern = "mixed"

    return {
        "gold_positions": sorted_positions,
        "num_gold_contexts": len(sorted_positions),
        "inter_gold_distances": inter_gold_distances,
        "min_inter_gold_distance": min_gap,
        "max_inter_gold_distance": max_gap,
        "avg_inter_gold_distance": avg_gap,
        "distance_from_start": distance_from_start,
        "distance_from_end": distance_from_end,
        "normalized_positions": normalized_positions,
        "avg_normalized_position": statistics.mean(normalized_positions),
        "position_pattern": pattern,
    }


def analyze_performance_by_position(all_examples_with_metrics: List[tuple]) -> dict:
    """Analyze performance grouped by position patterns.

    Args:
        all_examples_with_metrics: List of (metrics, example) tuples

    Returns:
        Dictionary with aggregated statistics by position pattern
    """
    pattern_performance = defaultdict(list)
    distance_performance = defaultdict(list)

    for metrics, example in all_examples_with_metrics:
        # Group by position pattern
        pattern = metrics.get("position_pattern", "unknown")
        em_score = metrics.get("best_subspan_em", 0)
        pattern_performance[pattern].append(em_score)

        # Group by inter-gold distance (for multi-hop)
        avg_distance = metrics.get("avg_inter_gold_distance")
        if avg_distance is not None:
            # Bucket distances
            if avg_distance < 5:
                bucket = "very_close_<5"
            elif avg_distance < 10:
                bucket = "close_5-10"
            elif avg_distance < 15:
                bucket = "medium_10-15"
            else:
                bucket = "far_>=15"
            distance_performance[bucket].append(em_score)

    # Calculate statistics for each group
    results = {
        "by_position_pattern": {},
        "by_inter_gold_distance": {},
    }

    for pattern, scores in pattern_performance.items():
        results["by_position_pattern"][pattern] = {
            "count": len(scores),
            "mean_em": statistics.mean(scores),
            "median_em": statistics.median(scores),
            "stdev_em": statistics.stdev(scores) if len(scores) > 1 else 0,
        }

    for bucket, scores in distance_performance.items():
        results["by_inter_gold_distance"][bucket] = {
            "count": len(scores),
            "mean_em": statistics.mean(scores),
            "median_em": statistics.median(scores),
            "stdev_em": statistics.stdev(scores) if len(scores) > 1 else 0,
        }

    return results


def get_metrics_for_example(example: dict) -> tuple:
    """Calculate metrics for a single example.

    Args:
        example: Dictionary with question, answers, model_answer, and context info

    Returns:
        Tuple of (metrics_dict, example)
    """
    gold_answers = example["answers"]
    model_answer = example["model_answer"]

    # NOTE: Take everything up to the first newline to prevent copying input
    model_answer = model_answer.split("\n")[0].strip()

    example_metrics = {}

    # Calculate standard QA metrics
    for (metric, metric_name) in METRICS:
        example_metrics[metric_name] = metric(
            prediction=model_answer,
            ground_truths=gold_answers
        )

    # Calculate position-aware metrics if available
    if "gold_positions" in example and "ctxs" in example:
        gold_positions = example["gold_positions"]
        num_total = len(example["ctxs"])
        position_metrics = calculate_position_metrics(gold_positions, num_total)
        example_metrics.update(position_metrics)

    # Add metadata
    if "placement_strategy" in example:
        example_metrics["placement_strategy"] = example["placement_strategy"]

    if "num_gold_contexts" in example:
        example_metrics["num_gold_contexts"] = example["num_gold_contexts"]

    return (example_metrics, example)


def main(input_path, output_path, analyze_by_position):
    """Main evaluation function."""

    logger.info(f"Loading examples from {input_path}")
    all_examples = []
    with xopen(input_path) as fin:
        for line in tqdm(fin, desc="Loading examples"):
            input_example = json.loads(line)
            all_examples.append(input_example)

    logger.info(f"Loaded {len(all_examples)} examples")

    # Compute metrics for all examples
    logger.info("Computing metrics")
    all_example_metrics = []
    for example in tqdm(all_examples, desc="Computing metrics"):
        all_example_metrics.append(get_metrics_for_example(example))

    # Calculate overall average metrics
    logger.info("\n" + "="*60)
    logger.info("OVERALL METRICS")
    logger.info("="*60)

    for (_, metric_name) in METRICS:
        average_metric_value = statistics.mean(
            example_metrics[metric_name] for (example_metrics, _) in all_example_metrics
        )
        logger.info(f"{metric_name}: {average_metric_value:.4f}")

    # Analyze performance by position if requested
    if analyze_by_position:
        logger.info("\n" + "="*60)
        logger.info("POSITION-AWARE ANALYSIS")
        logger.info("="*60)

        position_analysis = analyze_performance_by_position(all_example_metrics)

        logger.info("\nPerformance by Position Pattern:")
        for pattern, stats in sorted(position_analysis["by_position_pattern"].items()):
            logger.info(f"\n  {pattern}:")
            logger.info(f"    Count: {stats['count']}")
            logger.info(f"    Mean EM: {stats['mean_em']:.4f}")
            logger.info(f"    Median EM: {stats['median_em']:.4f}")
            logger.info(f"    Std Dev: {stats['stdev_em']:.4f}")

        if position_analysis["by_inter_gold_distance"]:
            logger.info("\nPerformance by Inter-Gold Distance:")
            for bucket, stats in sorted(position_analysis["by_inter_gold_distance"].items()):
                logger.info(f"\n  {bucket}:")
                logger.info(f"    Count: {stats['count']}")
                logger.info(f"    Mean EM: {stats['mean_em']:.4f}")
                logger.info(f"    Median EM: {stats['median_em']:.4f}")
                logger.info(f"    Std Dev: {stats['stdev_em']:.4f}")

        # Save detailed analysis
        if output_path:
            analysis_output_path = output_path.replace('.jsonl', '_analysis.json')
            with open(analysis_output_path, 'w') as f:
                json.dump(position_analysis, f, indent=2, ensure_ascii=False)
            logger.info(f"\nDetailed analysis saved to {analysis_output_path}")

    # Write individual example metrics if output path specified
    if output_path:
        logger.info(f"\nWriting results to {output_path}")
        with xopen(output_path, "w") as f:
            for (example_metrics, example) in all_example_metrics:
                example_with_metrics = deepcopy(example)
                for metric_name, metric_value in example_metrics.items():
                    example_with_metrics[f"metric_{metric_name}"] = metric_value
                f.write(json.dumps(example_with_metrics, ensure_ascii=False) + "\n")
        logger.info(f"Results written to {output_path}")


if __name__ == "__main__":
    logging.basicConfig(
        format="%(asctime)s - %(module)s - %(levelname)s - %(message)s",
        level=logging.INFO
    )

    parser = argparse.ArgumentParser(
        description="Evaluate multi-hop QA predictions with position analysis"
    )
    parser.add_argument(
        "--input-path",
        required=True,
        help="Path to JSONL file with model predictions and answers"
    )
    parser.add_argument(
        "--output-path",
        help="Path to write evaluation results with metrics"
    )
    parser.add_argument(
        "--analyze-by-position",
        action="store_true",
        help="Perform detailed analysis grouped by gold context positions"
    )

    args = parser.parse_args()

    logger.info("Running %s", " ".join(sys.argv))
    main(
        args.input_path,
        args.output_path,
        args.analyze_by_position
    )
    logger.info("Finished running %s", sys.argv[0])
