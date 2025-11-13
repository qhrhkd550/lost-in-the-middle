# Multi-Hop QA 실험 가이드

이 가이드는 금융법 조항 데이터를 활용한 Multi-hop QA 실험을 위한 도구 사용법을 설명합니다.

## 목차

- [개요](#개요)
- [데이터 준비](#데이터-준비)
- [데이터 생성](#데이터-생성)
- [배치 전략](#배치-전략)
- [실험 예제](#실험-예제)
- [평가](#평가)
- [분석](#분석)

## 개요

**Multi-hop QA**는 여러 문서(법조항)에 걸친 정보를 종합하여 답변해야 하는 질문-답변 태스크입니다.

기존 "Lost in the Middle" 연구는 **단일 정답 문서**의 위치가 성능에 미치는 영향을 분석했다면, 이 확장 버전은 **여러 정답 문서 간의 거리와 배치**가 추론 능력에 미치는 영향을 실험합니다.

### 핵심 질문

1. 여러 정답 조항이 멀리 떨어져 있을 때 모델 성능이 저하되는가?
2. 정답 조항이 컨텍스트 중간에 분산되어 있을 때 성능이 얼마나 감소하는가?
3. 최적의 정답 조항 배치 전략은 무엇인가?

---

## 데이터 준비

### 입력 CSV 형식

CSV 파일은 다음 컬럼을 포함해야 합니다:

```csv
question,answer,context
"상장회사의 자사주 매입 한도는?","발행주식총수의 10%","제165조 (자기주식의 취득) 회사는 발행주식총수의 10%를 초과하여 자기주식을 취득할 수 없다..."
```

**필수 컬럼:**
- `question`: 질문 텍스트
- `answer`: 정답 텍스트
- `context`: 법조항 및 내용 (여러 조항이 포함될 수 있음)

**Context 컬럼 형식:**

```
제165조 (자기주식의 취득)
회사는 발행주식총수의 10%를 초과하여 자기주식을 취득할 수 없다.

제170조 (취득 절차)
자기주식을 취득하려는 회사는 이사회 결의를 거쳐야 한다.
```

스크립트는 자동으로 "제XXX조" 패턴을 인식하여 조항을 분리합니다.

### Distractor 데이터 (선택사항)

추가 distractor 조항을 제공하려면 별도의 CSV 파일을 준비하세요:

```csv
context
"제200조 (배당) 회사는 이익배당을 실시할 수 있다..."
"제250조 (합병) 회사는 다른 회사와 합병할 수 있다..."
```

---

## 데이터 생성

### 기본 사용법

```bash
python -u ./scripts/make_multihop_qa_data.py \
    --input-csv data/financial_law_qa.csv \
    --num-gold-contexts 3 \
    --num-distractor-contexts 17 \
    --placement-strategy evenly_distributed \
    --output-path qa_data/multihop_evenly_distributed.jsonl.gz
```

### 주요 파라미터

| 파라미터 | 설명 | 예시 |
|---------|------|------|
| `--num-gold-contexts` | 정답 조항 개수 | `3` |
| `--num-distractor-contexts` | 무관한 조항 개수 | `17` |
| `--placement-strategy` | 배치 전략 ([아래 참조](#배치-전략)) | `evenly_distributed` |
| `--gold-positions` | 커스텀 위치 (custom 전략용) | `2,10,18` |
| `--min-distance` | 조항 간 최소 거리 (random 전략용) | `5` |
| `--distractor-csv` | 추가 distractor CSV 경로 | `data/distractors.csv` |
| `--num-examples` | 생성할 예제 개수 | `500` |
| `--seed` | 랜덤 시드 | `42` |

### CSV 컬럼 커스터마이징

기본 컬럼명이 다르다면:

```bash
python -u ./scripts/make_multihop_qa_data.py \
    --input-csv data/my_data.csv \
    --context-column "legal_text" \
    --question-column "query" \
    --answer-column "response" \
    ...
```

---

## 배치 전략

### 1. `all_start` - 모두 처음에

정답 조항들을 컨텍스트 **처음**에 밀집 배치

```
위치: [0, 1, 2] (3개 정답 조항)
```

**실험 목적**: 정답이 처음에 있을 때의 baseline 성능 측정

```bash
--placement-strategy all_start
```

---

### 2. `all_end` - 모두 끝에

정답 조항들을 컨텍스트 **끝**에 밀집 배치

```
위치: [17, 18, 19] (총 20개 중)
```

**실험 목적**: Recency bias 효과 측정

```bash
--placement-strategy all_end
```

---

### 3. `evenly_distributed` - 균등 분산

정답 조항들을 **균등하게 분산** 배치

```
위치: [0, 10, 19] (총 20개 중 3개)
```

**실험 목적**: "Lost in the Middle" 효과를 multi-hop에서 측정

```bash
--placement-strategy evenly_distributed
```

---

### 4. `middle_clustered` - 중간 밀집

정답 조항들을 **중간 부분에 밀집** 배치

```
위치: [8, 9, 10] (총 20개 중)
```

**실험 목적**: 중간 위치에서의 multi-hop 추론 능력 측정

```bash
--placement-strategy middle_clustered
```

---

### 5. `edges_only` - 양 끝만

정답 조항들을 **처음과 끝**에 분산 배치

```
위치: [0, 1, 18, 19] (4개 정답 조항)
```

**실험 목적**: Primacy + Recency 효과 측정

```bash
--placement-strategy edges_only
```

---

### 6. `random` - 랜덤

정답 조항들을 **무작위**로 배치

```
위치: [3, 12, 17] (랜덤)
```

**실험 목적**: 다양한 조건에서의 평균 성능 측정

```bash
--placement-strategy random \
--min-distance 5  # 조항 간 최소 5칸 간격
```

---

### 7. `custom` - 커스텀

**직접 지정한 위치**에 배치

```
위치: [2, 10, 18] (사용자 지정)
```

**실험 목적**: 특정 가설 검증용 맞춤 배치

```bash
--placement-strategy custom \
--gold-positions 2,10,18
```

---

## 실험 예제

### 실험 1: 모든 배치 전략 비교

```bash
#!/bin/bash

STRATEGIES=("all_start" "all_end" "evenly_distributed" "middle_clustered" "edges_only")

for strategy in "${STRATEGIES[@]}"; do
    echo "Generating data for strategy: $strategy"
    python -u ./scripts/make_multihop_qa_data.py \
        --input-csv data/financial_law_qa.csv \
        --num-gold-contexts 3 \
        --num-distractor-contexts 17 \
        --placement-strategy $strategy \
        --output-path qa_data/multihop_${strategy}.jsonl.gz \
        --num-examples 500 \
        --seed 42
done
```

### 실험 2: 정답 조항 간 거리 실험

```bash
#!/bin/bash

# 3개 정답 조항을 다양한 거리로 배치
python ./scripts/make_multihop_qa_data.py \
    --input-csv data/financial_law_qa.csv \
    --num-gold-contexts 3 \
    --num-distractor-contexts 17 \
    --placement-strategy custom \
    --gold-positions 0,1,2 \
    --output-path qa_data/distance_close.jsonl.gz

python ./scripts/make_multihop_qa_data.py \
    --input-csv data/financial_law_qa.csv \
    --num-gold-contexts 3 \
    --num-distractor-contexts 17 \
    --placement-strategy custom \
    --gold-positions 0,9,19 \
    --output-path qa_data/distance_far.jsonl.gz
```

### 실험 3: 정답 조항 개수별 비교

```bash
#!/bin/bash

for num_gold in 2 3 4 5; do
    echo "Generating data with $num_gold gold contexts"
    python ./scripts/make_multihop_qa_data.py \
        --input-csv data/financial_law_qa.csv \
        --num-gold-contexts $num_gold \
        --num-distractor-contexts $((20 - num_gold)) \
        --placement-strategy evenly_distributed \
        --output-path qa_data/multihop_${num_gold}_gold.jsonl.gz \
        --seed 42
done
```

---

## 평가

### 기본 평가

```bash
python -u ./scripts/evaluate_multihop_qa_responses.py \
    --input-path predictions.jsonl.gz \
    --output-path evaluation_results.jsonl.gz
```

### 위치별 상세 분석

```bash
python -u ./scripts/evaluate_multihop_qa_responses.py \
    --input-path predictions.jsonl.gz \
    --output-path evaluation_results.jsonl.gz \
    --analyze-by-position
```

**출력 예시:**

```
==============================================================
OVERALL METRICS
==============================================================
best_subspan_em: 0.6542

==============================================================
POSITION-AWARE ANALYSIS
==============================================================

Performance by Position Pattern:

  clustered_start:
    Count: 120
    Mean EM: 0.7583
    Median EM: 1.0000
    Std Dev: 0.4301

  evenly_distributed:
    Count: 150
    Mean EM: 0.5800
    Median EM: 1.0000
    Std Dev: 0.4951

  clustered_middle:
    Count: 130
    Mean EM: 0.4923
    Median EM: 0.0000
    Std Dev: 0.5018

Performance by Inter-Gold Distance:

  very_close_<5:
    Count: 80
    Mean EM: 0.7250
    Median EM: 1.0000
    Std Dev: 0.4493

  medium_10-15:
    Count: 90
    Mean EM: 0.5778
    Median EM: 1.0000
    Std Dev: 0.4966
```

---

## 분석

### 평가 메트릭

1. **best_subspan_em**: 정답이 예측값에 포함되면 1.0, 아니면 0.0
2. **position_pattern**: 정답 조항 배치 패턴 분류
3. **inter_gold_distances**: 정답 조항 간 거리
4. **distance_from_start/end**: 첫/마지막 조항까지의 거리

### 출력 파일

1. **evaluation_results.jsonl.gz**: 예제별 상세 메트릭
2. **evaluation_results_analysis.json**: 집계된 통계 분석

### 결과 해석

**높은 성능을 보이는 경우:**
- 정답 조항이 처음/끝에 밀집
- 조항 간 거리가 가까움 (<5)

**낮은 성능을 보이는 경우:**
- 정답 조항이 중간에 분산
- 조항 간 거리가 멂 (>10)

**시사점:**
- RAG 시스템 설계 시 관련 정보를 가깝게 배치
- 프롬프트 최적화: 중요 정보를 처음/끝으로

---

## 프롬프트 스타일

`get_multihop_qa_prompt()` 함수는 3가지 스타일을 지원합니다:

### 1. Basic (기본)

```python
from lost_in_the_middle.prompting import get_multihop_qa_prompt, Document

prompt = get_multihop_qa_prompt(
    question="상장회사의 자사주 매입 한도는?",
    documents=documents,
    prompt_style="basic"
)
```

### 2. With Citation (출처 명시)

```python
prompt = get_multihop_qa_prompt(
    question="상장회사의 자사주 매입 한도는?",
    documents=documents,
    prompt_style="with_citation"
)
```

모델에게 참조한 조항 번호를 명시하도록 요구합니다.

### 3. With Reasoning (추론 과정)

```python
prompt = get_multihop_qa_prompt(
    question="상장회사의 자사주 매입 한도는?",
    documents=documents,
    prompt_style="with_reasoning"
)
```

단계별 추론 과정을 보여주도록 유도합니다.

---

## 예제 데이터 형식

생성된 JSONL 파일의 각 줄은 다음 형식입니다:

```json
{
  "question": "상장회사가 자사주 매입 시 필요한 절차는?",
  "answers": ["이사회 결의"],
  "ctxs": [
    {
      "title": "제165조",
      "text": "회사는 발행주식총수의 10%를 초과하여...",
      "hasanswer": true,
      "isgold": true
    },
    {
      "title": "제200조",
      "text": "배당에 관한 규정...",
      "hasanswer": false,
      "isgold": false
    },
    ...
  ],
  "num_gold_contexts": 3,
  "gold_positions": [2, 10, 18],
  "placement_strategy": "evenly_distributed",
  "example_id": 42
}
```

---

## 문제 해결

### 에러: "Not enough distractor contexts"

**원인**: Distractor 조항이 부족합니다.

**해결책:**
1. `--distractor-csv`로 추가 조항 제공
2. `--num-distractor-contexts` 값 줄이기
3. 입력 CSV에 더 많은 조항 포함

### 에러: "No contexts contain the answer"

**원인**: Context에 정답이 포함되어 있지 않습니다.

**해결책:**
1. CSV의 answer와 context 내용 확인
2. 대소문자 또는 공백 차이 확인

### 성능 문제

**대용량 데이터 처리:**

```bash
# 배치로 나누어 처리
python ./scripts/make_multihop_qa_data.py \
    --input-csv data/large_dataset.csv \
    --num-examples 1000 \  # 1000개씩 생성
    --seed 42 \
    ...
```

---

## 참고자료

1. **원본 논문**: [Lost in the Middle: How Language Models Use Long Contexts](https://arxiv.org/abs/2307.03172)
2. **확장 논문**: [Lost in the Middle, and In-Between: Enhancing Language Models' Ability to Reason Over Long Contexts in Multi-Hop QA](https://arxiv.org/abs/2412.10079)

---

## 라이선스

이 확장 버전은 원본 "Lost in the Middle" 프로젝트의 라이선스를 따릅니다.
