#!/usr/bin/env python3
"""Create multi-hop QA data from CSV with financial law articles.

This script generates multi-hop QA datasets where multiple context passages
(gold documents) are required to answer a question, and their positions can be
manipulated to test language models' ability to reason across long contexts.

Usage:
```
python -u ./scripts/make_multihop_qa_data.py \
    --input-csv financial_law_qa.csv \
    --num-gold-contexts 3 \
    --num-distractor-contexts 17 \
    --placement-strategy evenly_distributed \
    --output-path qa_data/multihop_financial_law.jsonl.gz
```

Placement Strategies:
- all_start: All gold contexts at the beginning (e.g., 0,1,2)
- all_end: All gold contexts at the end (e.g., 17,18,19)
- evenly_distributed: Gold contexts evenly distributed (e.g., 0,10,19)
- middle_clustered: Gold contexts clustered in the middle (e.g., 8,9,10)
- edges_only: Gold contexts at start and end edges (e.g., 0,1,18,19)
- custom: Custom positions specified by --gold-positions
"""
import argparse
import csv
import json
import logging
import random
import sys
from copy import deepcopy
from typing import List, Tuple

from tqdm import tqdm
from xopen import xopen

logger = logging.getLogger(__name__)


def parse_context_column(context_text: str) -> List[dict]:
    """Parse context column that may contain multiple law articles.

    Expected format examples:
    - Single article: "제165조 (내용...)"
    - Multiple articles separated by newlines or delimiters

    Returns a list of context chunks with title and text.
    """
    # Try to split by common patterns in legal documents
    chunks = []

    # Split by article markers (e.g., "제123조", "Article 123")
    import re
    # Pattern to match Korean law article format: 제XXX조
    article_pattern = r'(제\s*\d+\s*조[^(]*(?:\([^)]*\))?)'

    matches = list(re.finditer(article_pattern, context_text))

    if matches:
        for i, match in enumerate(matches):
            start = match.start()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(context_text)
            article_text = context_text[start:end].strip()

            # Extract article number as title
            title_match = re.match(r'(제\s*\d+\s*조[^(]*(?:\([^)]*\))?)', article_text)
            if title_match:
                title = title_match.group(1).strip()
                content = article_text[len(title):].strip()
            else:
                title = "법조항"
                content = article_text

            chunks.append({
                "title": title,
                "text": content if content else article_text,
                "hasanswer": None,  # To be determined
                "isgold": None  # To be determined
            })
    else:
        # Fallback: treat entire context as single chunk
        chunks.append({
            "title": "법조항",
            "text": context_text.strip(),
            "hasanswer": None,
            "isgold": None
        })

    return chunks


def check_answer_in_text(text: str, answers: List[str]) -> bool:
    """Check if any answer appears in the text."""
    text_lower = text.lower()
    for answer in answers:
        if answer.lower() in text_lower:
            return True
    return False


def calculate_gold_positions(
    num_total: int,
    num_gold: int,
    strategy: str,
    custom_positions: List[int] = None,
    min_distance: int = None
) -> List[int]:
    """Calculate positions for gold contexts based on strategy.

    Args:
        num_total: Total number of contexts (gold + distractors)
        num_gold: Number of gold contexts
        strategy: Placement strategy
        custom_positions: Custom positions for 'custom' strategy
        min_distance: Minimum distance between gold contexts

    Returns:
        List of positions (0-indexed) where gold contexts should be placed
    """
    if num_gold > num_total:
        raise ValueError(f"num_gold ({num_gold}) cannot exceed num_total ({num_total})")

    if strategy == "all_start":
        return list(range(num_gold))

    elif strategy == "all_end":
        return list(range(num_total - num_gold, num_total))

    elif strategy == "evenly_distributed":
        if num_gold == 1:
            return [num_total // 2]
        # Distribute evenly across the entire range
        step = num_total / (num_gold + 1)
        positions = [int(step * (i + 1)) for i in range(num_gold)]
        # Ensure positions are within bounds and unique
        positions = sorted(list(set([max(0, min(p, num_total - 1)) for p in positions])))
        # If we lost positions due to duplicates, add some at the end
        while len(positions) < num_gold:
            positions.append(num_total - (num_gold - len(positions)))
        return sorted(positions[:num_gold])

    elif strategy == "middle_clustered":
        middle = num_total // 2
        start = middle - num_gold // 2
        start = max(0, start)
        positions = list(range(start, start + num_gold))
        # Ensure we don't exceed bounds
        if positions[-1] >= num_total:
            offset = positions[-1] - num_total + 1
            positions = [p - offset for p in positions]
        return positions

    elif strategy == "edges_only":
        # Place half at start, half at end
        num_start = num_gold // 2
        num_end = num_gold - num_start
        positions = list(range(num_start)) + list(range(num_total - num_end, num_total))
        return sorted(positions)

    elif strategy == "random":
        positions = sorted(random.sample(range(num_total), num_gold))
        if min_distance:
            # Ensure minimum distance between consecutive gold contexts
            valid = False
            max_attempts = 100
            attempts = 0
            while not valid and attempts < max_attempts:
                positions = sorted(random.sample(range(num_total), num_gold))
                valid = all(positions[i+1] - positions[i] >= min_distance
                           for i in range(len(positions) - 1))
                attempts += 1
            if not valid:
                logger.warning(f"Could not satisfy min_distance={min_distance} after {max_attempts} attempts")
        return positions

    elif strategy == "custom":
        if not custom_positions:
            raise ValueError("custom_positions must be provided for 'custom' strategy")
        if len(custom_positions) != num_gold:
            raise ValueError(f"Length of custom_positions ({len(custom_positions)}) must equal num_gold ({num_gold})")
        if any(p < 0 or p >= num_total for p in custom_positions):
            raise ValueError(f"All positions must be in range [0, {num_total})")
        return sorted(custom_positions)

    else:
        raise ValueError(f"Unknown placement strategy: {strategy}")


def create_multihop_example(
    question: str,
    answer: str,
    gold_contexts: List[dict],
    distractor_contexts: List[dict],
    gold_positions: List[int],
    num_total_contexts: int
) -> dict:
    """Create a multi-hop QA example with specified gold positions.

    Args:
        question: Question text
        answer: Answer text (can be list or string)
        gold_contexts: List of gold context chunks
        distractor_contexts: List of distractor context chunks
        gold_positions: Positions where gold contexts should be placed
        num_total_contexts: Total number of contexts in final example

    Returns:
        Dictionary with question, answers, and contexts in specified order
    """
    if len(gold_contexts) != len(gold_positions):
        raise ValueError("Number of gold contexts must match number of gold positions")

    num_distractors_needed = num_total_contexts - len(gold_contexts)
    if len(distractor_contexts) < num_distractors_needed:
        raise ValueError(
            f"Not enough distractor contexts. Need {num_distractors_needed}, "
            f"but only have {len(distractor_contexts)}"
        )

    # Sample distractors
    selected_distractors = random.sample(distractor_contexts, num_distractors_needed)

    # Mark contexts
    for ctx in gold_contexts:
        ctx["isgold"] = True
        ctx["hasanswer"] = True

    for ctx in selected_distractors:
        ctx["isgold"] = False
        ctx["hasanswer"] = False

    # Build final context list
    final_contexts = [None] * num_total_contexts

    # Place gold contexts at specified positions
    for gold_ctx, pos in zip(gold_contexts, gold_positions):
        final_contexts[pos] = deepcopy(gold_ctx)

    # Fill remaining positions with distractors
    distractor_idx = 0
    for i in range(num_total_contexts):
        if final_contexts[i] is None:
            final_contexts[i] = deepcopy(selected_distractors[distractor_idx])
            distractor_idx += 1

    # Ensure answer is a list
    if isinstance(answer, str):
        answers = [answer]
    else:
        answers = answer

    return {
        "question": question,
        "answers": answers,
        "ctxs": final_contexts,
        "num_gold_contexts": len(gold_contexts),
        "gold_positions": gold_positions,
        "placement_strategy": "custom"  # Will be updated by caller
    }


def main(
    input_csv,
    output_path,
    num_gold_contexts,
    num_distractor_contexts,
    placement_strategy,
    gold_positions,
    min_distance,
    context_column,
    question_column,
    answer_column,
    distractor_csv,
    num_examples,
    seed
):
    if seed is not None:
        random.seed(seed)

    num_total_contexts = num_gold_contexts + num_distractor_contexts

    logger.info(f"Reading input CSV from {input_csv}")
    logger.info(f"Configuration:")
    logger.info(f"  - Gold contexts: {num_gold_contexts}")
    logger.info(f"  - Distractor contexts: {num_distractor_contexts}")
    logger.info(f"  - Total contexts: {num_total_contexts}")
    logger.info(f"  - Placement strategy: {placement_strategy}")
    logger.info(f"  - Min distance: {min_distance}")

    # Read input CSV
    examples = []
    with open(input_csv, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            examples.append(row)

    logger.info(f"Loaded {len(examples)} examples from input CSV")

    # Read distractor CSV if provided
    distractor_pool = []
    if distractor_csv:
        logger.info(f"Loading distractors from {distractor_csv}")
        with open(distractor_csv, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                context_text = row[context_column]
                chunks = parse_context_column(context_text)
                distractor_pool.extend(chunks)
        logger.info(f"Loaded {len(distractor_pool)} distractor contexts")

    # Limit number of examples if specified
    if num_examples and num_examples < len(examples):
        examples = random.sample(examples, num_examples)
        logger.info(f"Sampled {num_examples} examples")

    num_output_examples = 0
    num_skipped = 0

    with xopen(output_path, "w") as fout:
        for example_idx, row in enumerate(tqdm(examples, desc="Processing examples")):
            try:
                question = row[question_column]
                answer = row[answer_column]
                context_text = row[context_column]

                # Parse contexts from the context column
                all_contexts = parse_context_column(context_text)

                # Determine which contexts contain the answer
                answers_list = [answer] if isinstance(answer, str) else answer
                gold_contexts = []
                local_distractors = []

                for ctx in all_contexts:
                    if check_answer_in_text(ctx["text"], answers_list):
                        gold_contexts.append(ctx)
                    else:
                        local_distractors.append(ctx)

                # If we don't have enough gold contexts from this example,
                # we might need to use all of them or skip
                if len(gold_contexts) == 0:
                    logger.warning(f"Example {example_idx}: No contexts contain the answer, skipping")
                    num_skipped += 1
                    continue

                # Use up to num_gold_contexts
                if len(gold_contexts) < num_gold_contexts:
                    logger.debug(
                        f"Example {example_idx}: Only found {len(gold_contexts)} gold contexts, "
                        f"using all of them (requested {num_gold_contexts})"
                    )
                    selected_gold = gold_contexts
                else:
                    selected_gold = random.sample(gold_contexts, num_gold_contexts)

                # Combine local and pool distractors
                all_distractors = local_distractors + distractor_pool

                if len(all_distractors) < num_distractor_contexts:
                    logger.warning(
                        f"Example {example_idx}: Not enough distractors "
                        f"(need {num_distractor_contexts}, have {len(all_distractors)}), skipping"
                    )
                    num_skipped += 1
                    continue

                # Calculate gold positions based on strategy
                current_gold_positions = calculate_gold_positions(
                    num_total=num_total_contexts,
                    num_gold=len(selected_gold),
                    strategy=placement_strategy,
                    custom_positions=gold_positions,
                    min_distance=min_distance
                )

                # Create multi-hop example
                multihop_example = create_multihop_example(
                    question=question,
                    answer=answer,
                    gold_contexts=selected_gold,
                    distractor_contexts=all_distractors,
                    gold_positions=current_gold_positions,
                    num_total_contexts=num_total_contexts
                )

                multihop_example["placement_strategy"] = placement_strategy
                multihop_example["example_id"] = example_idx

                fout.write(json.dumps(multihop_example, ensure_ascii=False) + "\n")
                num_output_examples += 1

            except Exception as e:
                logger.error(f"Error processing example {example_idx}: {e}")
                num_skipped += 1
                continue

    logger.info(f"Successfully created {num_output_examples} multi-hop examples")
    logger.info(f"Skipped {num_skipped} examples due to errors or insufficient contexts")


if __name__ == "__main__":
    logging.basicConfig(
        format="%(asctime)s - %(module)s - %(levelname)s - %(message)s",
        level=logging.INFO
    )

    parser = argparse.ArgumentParser(
        description="Create multi-hop QA data from CSV with financial law articles"
    )

    # Input/Output
    parser.add_argument(
        "--input-csv",
        required=True,
        help="Path to input CSV file with questions and contexts"
    )
    parser.add_argument(
        "--output-path",
        required=True,
        help="Path to output JSONL file (can be .gz)"
    )

    # Context configuration
    parser.add_argument(
        "--num-gold-contexts",
        type=int,
        default=3,
        help="Number of gold (answer-containing) contexts per example"
    )
    parser.add_argument(
        "--num-distractor-contexts",
        type=int,
        default=17,
        help="Number of distractor (non-answer) contexts per example"
    )

    # Placement strategy
    parser.add_argument(
        "--placement-strategy",
        choices=["all_start", "all_end", "evenly_distributed", "middle_clustered",
                 "edges_only", "random", "custom"],
        default="evenly_distributed",
        help="Strategy for placing gold contexts among distractors"
    )
    parser.add_argument(
        "--gold-positions",
        type=lambda s: [int(x) for x in s.split(",")],
        help="Comma-separated list of positions for gold contexts (for 'custom' strategy). "
             "Example: '2,10,18' places gold contexts at indices 2, 10, and 18"
    )
    parser.add_argument(
        "--min-distance",
        type=int,
        help="Minimum distance between consecutive gold contexts (for 'random' strategy)"
    )

    # CSV column names
    parser.add_argument(
        "--context-column",
        default="context",
        help="Name of the column containing context/law articles"
    )
    parser.add_argument(
        "--question-column",
        default="question",
        help="Name of the column containing questions"
    )
    parser.add_argument(
        "--answer-column",
        default="answer",
        help="Name of the column containing answers"
    )

    # Optional distractor pool
    parser.add_argument(
        "--distractor-csv",
        help="Optional CSV file with additional distractor contexts"
    )

    # Sampling
    parser.add_argument(
        "--num-examples",
        type=int,
        help="Number of examples to generate (randomly sampled from input)"
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed for reproducibility"
    )

    args = parser.parse_args()

    # Validate arguments
    if args.placement_strategy == "custom" and not args.gold_positions:
        parser.error("--gold-positions is required when using 'custom' placement strategy")

    if args.gold_positions and len(args.gold_positions) != args.num_gold_contexts:
        parser.error(
            f"Number of positions in --gold-positions ({len(args.gold_positions)}) "
            f"must match --num-gold-contexts ({args.num_gold_contexts})"
        )

    logger.info("Running %s", " ".join(sys.argv))

    main(
        input_csv=args.input_csv,
        output_path=args.output_path,
        num_gold_contexts=args.num_gold_contexts,
        num_distractor_contexts=args.num_distractor_contexts,
        placement_strategy=args.placement_strategy,
        gold_positions=args.gold_positions,
        min_distance=args.min_distance,
        context_column=args.context_column,
        question_column=args.question_column,
        answer_column=args.answer_column,
        distractor_csv=args.distractor_csv,
        num_examples=args.num_examples,
        seed=args.seed
    )

    logger.info("Finished running %s", sys.argv[0])
