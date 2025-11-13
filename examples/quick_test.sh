#!/bin/bash
# Quick test script for multi-hop QA data generation
# Multi-hop QA 데이터 생성 빠른 테스트 스크립트

set -e

echo "=========================================="
echo "Multi-hop QA Quick Test"
echo "=========================================="

# Change to project root
cd "$(dirname "$0")/.."

# Create test output directory
TEST_OUTPUT_DIR="examples/test_output"
mkdir -p "$TEST_OUTPUT_DIR"

echo ""
echo "Test 1: Generate evenly_distributed data"
echo "------------------------------------------"
python -u ./scripts/make_multihop_qa_data.py \
    --input-csv examples/sample_financial_law_qa.csv \
    --num-gold-contexts 2 \
    --num-distractor-contexts 8 \
    --placement-strategy evenly_distributed \
    --output-path "$TEST_OUTPUT_DIR/test_evenly_distributed.jsonl.gz" \
    --num-examples 5 \
    --seed 42

echo ""
echo "Test 2: Generate custom positions data"
echo "------------------------------------------"
python -u ./scripts/make_multihop_qa_data.py \
    --input-csv examples/sample_financial_law_qa.csv \
    --num-gold-contexts 2 \
    --num-distractor-contexts 8 \
    --placement-strategy custom \
    --gold-positions 0,9 \
    --output-path "$TEST_OUTPUT_DIR/test_custom.jsonl.gz" \
    --num-examples 5 \
    --seed 42

echo ""
echo "Test 3: Generate all_start data"
echo "------------------------------------------"
python -u ./scripts/make_multihop_qa_data.py \
    --input-csv examples/sample_financial_law_qa.csv \
    --num-gold-contexts 2 \
    --num-distractor-contexts 8 \
    --placement-strategy all_start \
    --output-path "$TEST_OUTPUT_DIR/test_all_start.jsonl.gz" \
    --num-examples 5 \
    --seed 42

echo ""
echo "=========================================="
echo "✓ All tests passed!"
echo "=========================================="
echo ""
echo "Generated files:"
ls -lh "$TEST_OUTPUT_DIR"/*.jsonl.gz

echo ""
echo "Sample content from evenly_distributed:"
zcat "$TEST_OUTPUT_DIR/test_evenly_distributed.jsonl.gz" | head -1 | python -m json.tool

echo ""
echo "To test the complete pipeline:"
echo "1. Generate predictions with your LLM"
echo "2. Run evaluation:"
echo "   python ./scripts/evaluate_multihop_qa_responses.py \\"
echo "       --input-path predictions.jsonl.gz \\"
echo "       --output-path results.jsonl.gz \\"
echo "       --analyze-by-position"
echo ""
