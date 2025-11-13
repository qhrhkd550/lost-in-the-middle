#!/bin/bash
# Generate multi-hop QA data with all placement strategies (for separated CSV format)
# 모든 배치 전략으로 Multi-hop QA 데이터 생성 (구분된 CSV 형식용)

set -e  # Exit on error

# Configuration
INPUT_CSV="${1:-data/financial_law_qa.csv}"
OUTPUT_DIR="${2:-qa_data/multihop}"
NUM_GOLD="${3:-3}"
NUM_DISTRACTOR="${4:-17}"
NUM_EXAMPLES="${5:-500}"
SEED="${6:-42}"

echo "=========================================="
echo "Multi-hop QA Data Generation (Separated Format)"
echo "=========================================="
echo "Input CSV: $INPUT_CSV"
echo "Output Directory: $OUTPUT_DIR"
echo "Gold contexts: $NUM_GOLD"
echo "Distractor contexts: $NUM_DISTRACTOR"
echo "Number of examples: $NUM_EXAMPLES"
echo "Random seed: $SEED"
echo "=========================================="

# Create output directory
mkdir -p "$OUTPUT_DIR"

# Define strategies
STRATEGIES=("all_start" "all_end" "evenly_distributed" "middle_clustered" "edges_only")

# Generate data for each strategy
for strategy in "${STRATEGIES[@]}"; do
    echo ""
    echo "Processing strategy: $strategy"
    echo "------------------------------------------"

    OUTPUT_FILE="$OUTPUT_DIR/${strategy}_gold${NUM_GOLD}.jsonl.gz"

    python -u ./scripts/make_multihop_qa_data_from_separated.py \
        --input-csv "$INPUT_CSV" \
        --num-gold-contexts "$NUM_GOLD" \
        --num-distractor-contexts "$NUM_DISTRACTOR" \
        --placement-strategy "$strategy" \
        --output-path "$OUTPUT_FILE" \
        --num-examples "$NUM_EXAMPLES" \
        --seed "$SEED"

    echo "✓ Generated: $OUTPUT_FILE"
done

# Generate random strategy with different min distances
echo ""
echo "Processing strategy: random (with varying distances)"
echo "------------------------------------------"

for min_dist in 3 5 10; do
    OUTPUT_FILE="$OUTPUT_DIR/random_mindist${min_dist}_gold${NUM_GOLD}.jsonl.gz"

    python -u ./scripts/make_multihop_qa_data_from_separated.py \
        --input-csv "$INPUT_CSV" \
        --num-gold-contexts "$NUM_GOLD" \
        --num-distractor-contexts "$NUM_DISTRACTOR" \
        --placement-strategy "random" \
        --min-distance "$min_dist" \
        --output-path "$OUTPUT_FILE" \
        --num-examples "$NUM_EXAMPLES" \
        --seed "$SEED"

    echo "✓ Generated: $OUTPUT_FILE"
done

# Generate custom strategy examples
echo ""
echo "Processing strategy: custom (specific positions)"
echo "------------------------------------------"

# Calculate total contexts
TOTAL=$((NUM_GOLD + NUM_DISTRACTOR))

# Close positions (beginning)
if [ $NUM_GOLD -eq 3 ]; then
    POSITIONS="0,1,2"
elif [ $NUM_GOLD -eq 2 ]; then
    POSITIONS="0,1"
else
    POSITIONS="0"
fi

python -u ./scripts/make_multihop_qa_data_from_separated.py \
    --input-csv "$INPUT_CSV" \
    --num-gold-contexts "$NUM_GOLD" \
    --num-distractor-contexts "$NUM_DISTRACTOR" \
    --placement-strategy "custom" \
    --gold-positions "$POSITIONS" \
    --output-path "$OUTPUT_DIR/custom_close_positions.jsonl.gz" \
    --num-examples "$NUM_EXAMPLES" \
    --seed "$SEED"

echo "✓ Generated: $OUTPUT_DIR/custom_close_positions.jsonl.gz"

# Far positions (evenly spread across entire range)
if [ $NUM_GOLD -eq 3 ]; then
    POSITIONS="0,10,19"
elif [ $NUM_GOLD -eq 2 ]; then
    POSITIONS="0,$((TOTAL-1))"
else
    POSITIONS="$((TOTAL/2))"
fi

python -u ./scripts/make_multihop_qa_data_from_separated.py \
    --input-csv "$INPUT_CSV" \
    --num-gold-contexts "$NUM_GOLD" \
    --num-distractor-contexts "$NUM_DISTRACTOR" \
    --placement-strategy "custom" \
    --gold-positions "$POSITIONS" \
    --output-path "$OUTPUT_DIR/custom_far_positions.jsonl.gz" \
    --num-examples "$NUM_EXAMPLES" \
    --seed "$SEED"

echo "✓ Generated: $OUTPUT_DIR/custom_far_positions.jsonl.gz"

echo ""
echo "=========================================="
echo "✓ All variants generated successfully!"
echo "=========================================="
echo "Output files are in: $OUTPUT_DIR"
echo ""
echo "Total files generated:"
ls -lh "$OUTPUT_DIR" | grep ".jsonl.gz" | wc -l

echo ""
echo "Next steps:"
echo "1. Run your LLM on these datasets to generate predictions"
echo "2. Evaluate with: python ./scripts/evaluate_multihop_qa_responses.py"
echo ""
