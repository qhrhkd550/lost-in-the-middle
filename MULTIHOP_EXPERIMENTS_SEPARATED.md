# Multi-Hop QA 실험 가이드 (구분된 CSV 형식)

이 가이드는 **이미 gold와 distractor가 분리된 CSV 데이터**를 사용하는 경우의 사용법입니다.

## 📋 CSV 형식

### 필수 컬럼

```csv
context,question,gold_answer,expand_context
"제165조...
제170조...","질문","정답","제200조...
제300조..."
```

| 컬럼 | 설명 | 예시 |
|-----|------|------|
| `context` | **Gold contexts** (정답 포함 법조항들) | 제165조, 제170조 |
| `question` | 질문 | "자사주 매입 한도는?" |
| `gold_answer` | 정답 | "발행주식총수의 10%" |
| `expand_context` | **Distractors** (무관한 법조항들) | 제200조, 제300조, ... |

### 샘플 데이터

전체 예시는 `examples/sample_separated_financial_law.csv`를 참조하세요.

---

## 🚀 빠른 시작

### 1. 단일 전략으로 데이터 생성

```bash
python ./scripts/make_multihop_qa_data_from_separated.py \
    --input-csv your_data.csv \
    --num-gold-contexts 3 \
    --num-distractor-contexts 17 \
    --placement-strategy evenly_distributed \
    --output-path qa_data/multihop_evenly.jsonl.gz
```

### 2. 모든 전략 한 번에 생성

```bash
./scripts/generate_all_multihop_variants_separated.sh \
    your_data.csv \
    qa_data/multihop \
    3 17 500 42
```

**파라미터:**
1. 입력 CSV 경로
2. 출력 디렉토리
3. Gold contexts 개수
4. Distractor contexts 개수
5. 예제 개수
6. 랜덤 시드

---

## ⚙️ 주요 파라미터

### 필수 파라미터

| 파라미터 | 설명 |
|---------|------|
| `--input-csv` | 입력 CSV 파일 경로 |
| `--output-path` | 출력 JSONL 파일 경로 |

### Context 설정

| 파라미터 | 기본값 | 설명 |
|---------|-------|------|
| `--num-gold-contexts` | 3 | 사용할 gold context 개수 |
| `--num-distractor-contexts` | 17 | 사용할 distractor 개수 |

### 배치 전략

| 파라미터 | 값 | 설명 |
|---------|---|------|
| `--placement-strategy` | `evenly_distributed` | 배치 전략 선택 |

**사용 가능한 전략:**
- `all_start` - 모두 처음에
- `all_end` - 모두 끝에
- `evenly_distributed` - 균등 분산
- `middle_clustered` - 중간 밀집
- `edges_only` - 양 끝만
- `random` - 랜덤 (+ `--min-distance`)
- `custom` - 커스텀 (+ `--gold-positions`)

### 컬럼 이름 지정

기본 컬럼명이 다른 경우:

```bash
--context-column "gold_contexts" \
--expand-context-column "distractor_contexts" \
--question-column "query" \
--answer-column "answer"
```

### 기타 옵션

| 파라미터 | 기본값 | 설명 |
|---------|-------|------|
| `--num-examples` | (전체) | 생성할 예제 개수 (샘플링) |
| `--seed` | 42 | 랜덤 시드 |
| `--gold-positions` | - | 커스텀 위치 (예: `0,10,19`) |
| `--min-distance` | - | 최소 거리 (random 전략용) |

---

## 💡 사용 예시

### 예시 1: 모든 정답을 처음에 배치

```bash
python ./scripts/make_multihop_qa_data_from_separated.py \
    --input-csv data/financial_law.csv \
    --num-gold-contexts 3 \
    --num-distractor-contexts 17 \
    --placement-strategy all_start \
    --output-path qa_data/all_start.jsonl.gz
```

**결과:**
```
[0] ⭐ Gold 1
[1] ⭐ Gold 2
[2] ⭐ Gold 3
[3] Distractor 1
[4] Distractor 2
...
```

### 예시 2: 균등 분산 배치

```bash
python ./scripts/make_multihop_qa_data_from_separated.py \
    --input-csv data/financial_law.csv \
    --num-gold-contexts 3 \
    --num-distractor-contexts 17 \
    --placement-strategy evenly_distributed \
    --output-path qa_data/evenly_distributed.jsonl.gz
```

**결과:**
```
[0] Distractor 1
[1] Distractor 2
[2] Distractor 3
[3] Distractor 4
[4] Distractor 5
[5] ⭐ Gold 1
[6] Distractor 6
...
[12] ⭐ Gold 2
...
[19] ⭐ Gold 3
```

### 예시 3: 커스텀 위치 지정

```bash
python ./scripts/make_multihop_qa_data_from_separated.py \
    --input-csv data/financial_law.csv \
    --num-gold-contexts 3 \
    --num-distractor-contexts 17 \
    --placement-strategy custom \
    --gold-positions 2,10,18 \
    --output-path qa_data/custom_2_10_18.jsonl.gz
```

**결과:**
```
[0] Distractor 1
[1] Distractor 2
[2] ⭐ Gold 1
[3] Distractor 3
...
[10] ⭐ Gold 2
...
[18] ⭐ Gold 3
[19] Distractor 17
```

### 예시 4: 랜덤 배치 (최소 거리 5)

```bash
python ./scripts/make_multihop_qa_data_from_separated.py \
    --input-csv data/financial_law.csv \
    --num-gold-contexts 3 \
    --num-distractor-contexts 17 \
    --placement-strategy random \
    --min-distance 5 \
    --output-path qa_data/random_mindist5.jsonl.gz
```

Gold contexts 간 최소 5칸 간격 보장

---

## 🎯 실험 시나리오

### 시나리오 1: 위치별 성능 비교

```bash
# 1. 모든 전략으로 데이터 생성
./scripts/generate_all_multihop_variants_separated.sh \
    data/financial_law.csv \
    qa_data/position_test \
    3 17 500 42

# 2. LLM으로 예측 생성
# (각 파일에 대해 모델 실행)

# 3. 위치별 성능 분석
python ./scripts/evaluate_multihop_qa_responses.py \
    --input-path predictions_all_start.jsonl.gz \
    --output-path results_all_start.jsonl.gz \
    --analyze-by-position
```

### 시나리오 2: Gold contexts 개수 변화

```bash
for num_gold in 2 3 4 5; do
    num_dist=$((20 - num_gold))

    python ./scripts/make_multihop_qa_data_from_separated.py \
        --input-csv data/financial_law.csv \
        --num-gold-contexts $num_gold \
        --num-distractor-contexts $num_dist \
        --placement-strategy evenly_distributed \
        --output-path qa_data/gold${num_gold}_evenly.jsonl.gz
done
```

### 시나리오 3: 거리별 성능 테스트

```bash
# 가까운 거리 (0, 1, 2)
python ./scripts/make_multihop_qa_data_from_separated.py \
    --input-csv data/financial_law.csv \
    --placement-strategy custom \
    --gold-positions 0,1,2 \
    --output-path qa_data/distance_close.jsonl.gz

# 중간 거리 (0, 5, 10)
python ./scripts/make_multihop_qa_data_from_separated.py \
    --input-csv data/financial_law.csv \
    --placement-strategy custom \
    --gold-positions 0,5,10 \
    --output-path qa_data/distance_medium.jsonl.gz

# 먼 거리 (0, 10, 19)
python ./scripts/make_multihop_qa_data_from_separated.py \
    --input-csv data/financial_law.csv \
    --placement-strategy custom \
    --gold-positions 0,10,19 \
    --output-path qa_data/distance_far.jsonl.gz
```

---

## 📊 출력 형식

생성된 JSONL 파일의 각 줄:

```json
{
  "question": "자기주식을 취득할 수 있는 한도와 절차는?",
  "answers": ["발행주식총수의 100분의 10, 이사회 결의 필요"],
  "ctxs": [
    {
      "title": "제201조 (중간배당)",
      "text": "...",
      "hasanswer": false,
      "isgold": false
    },
    {
      "title": "제165조 (자기주식의 취득)",
      "text": "...",
      "hasanswer": true,
      "isgold": true
    },
    ...
  ],
  "num_gold_contexts": 2,
  "gold_positions": [2, 4],
  "placement_strategy": "evenly_distributed",
  "example_id": 0
}
```

---

## ⚠️ 주의사항

### 1. Context 개수 부족

**문제:**
```
WARNING: Not enough distractors (need 17, have 10), skipping
```

**해결:**
- `expand_context`에 더 많은 조항 포함
- `--num-distractor-contexts` 값을 줄임

### 2. Gold contexts 부족

CSV의 `context` 컬럼에 조항이 2개만 있는데 `--num-gold-contexts 3`으로 설정한 경우:
- 자동으로 2개만 사용됨
- 로그에 경고 출력

### 3. 컬럼명 불일치

**문제:**
```
KeyError: 'expand_context'
```

**해결:**
```bash
--context-column "your_context_column_name" \
--expand-context-column "your_distractor_column_name" \
--question-column "your_question_column_name" \
--answer-column "your_answer_column_name"
```

---

## 🔍 디버깅

### 생성된 데이터 확인

```bash
# 첫 번째 예제 확인
zcat qa_data/output.jsonl.gz | head -1 | python -m json.tool

# Gold 위치 확인
zcat qa_data/output.jsonl.gz | head -1 | \
    python -c "import json, sys; d=json.load(sys.stdin); print('Gold positions:', d['gold_positions'])"

# 총 예제 수 확인
zcat qa_data/output.jsonl.gz | wc -l
```

### 배치 확인 스크립트

```python
import json
import gzip

with gzip.open('qa_data/output.jsonl.gz', 'rt', encoding='utf-8') as f:
    example = json.loads(f.readline())

print(f"질문: {example['question']}")
print(f"Gold 위치: {example['gold_positions']}")
print(f"\n배치:")
for i, ctx in enumerate(example['ctxs']):
    marker = "⭐" if ctx['isgold'] else "  "
    print(f"{marker} [{i}] {ctx['title']}")
```

---

## 📈 평가

생성된 데이터로 LLM 예측을 받은 후:

```bash
python ./scripts/evaluate_multihop_qa_responses.py \
    --input-path predictions.jsonl.gz \
    --output-path results.jsonl.gz \
    --analyze-by-position
```

**출력 예시:**
```
OVERALL METRICS
best_subspan_em: 0.6542

POSITION-AWARE ANALYSIS

Performance by Position Pattern:
  clustered_start:
    Mean EM: 0.7583
  evenly_distributed:
    Mean EM: 0.5800
  clustered_middle:
    Mean EM: 0.4923

Performance by Inter-Gold Distance:
  very_close_<5:
    Mean EM: 0.7250
  medium_10-15:
    Mean EM: 0.5778
```

---

## 🆚 기존 스크립트와의 차이

| 기능 | `make_multihop_qa_data.py` | `make_multihop_qa_data_from_separated.py` |
|-----|---------------------------|------------------------------------------|
| Gold/Distractor 구분 | ❌ 자동 판별 필요 | ✅ 이미 구분됨 |
| 추가 Distractor CSV | ✅ 필요 | ❌ 불필요 |
| 처리 속도 | 느림 | 빠름 |
| 복잡도 | 높음 | 낮음 |
| **추천 사용 케이스** | 원본 NQ 같은 검색 결과 데이터 | 직접 준비한 금융법 데이터 |

---

## 📚 추가 자료

- 전체 실험 가이드: [MULTIHOP_EXPERIMENTS.md](./MULTIHOP_EXPERIMENTS.md)
- 원본 논문: [Lost in the Middle](https://arxiv.org/abs/2307.03172)
- 확장 논문: [Lost in the Middle, and In-Between](https://arxiv.org/abs/2412.10079)
