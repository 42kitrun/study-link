# study-link

카드 데이터를 검증·적재하고, 간격 반복(spaced repetition)으로 복습을 스케줄링하는 학습 API입니다.

> Built with Claude Duet. 이 레포는 Claude Duet과 함께 만들고 있습니다.

## 파이프라인 구조 (계획)

```
카드 데이터 → Pydantic 검증 → PostgreSQL 적재 → 퀴즈 → FSRS 스케줄링 → 대시보드
```

| 단계 | 내용 | 상태 |
| --- | --- | --- |
| 1 | FastAPI 기본 구조, `/health`, 테스트, CI | ✅ |
| 2 | 카드 스키마 정의와 Pydantic 검증 | ⏳ |
| 3 | PostgreSQL 적재 | ⏳ |
| 4 | 퀴즈 API | ⏳ |
| 5 | FSRS 기반 복습 스케줄링 | ⏳ |
| 6 | 학습 현황 대시보드 | ⏳ |

## 실행

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt

uvicorn app.main:app --reload   # http://127.0.0.1:8000/health
pytest
```

## 데이터

- 실제 학습 데이터는 `data/` 폴더에 두며, `.gitignore`로 레포에서 제외합니다.
- 형식 예시는 `samples/cards.sample.json`(일반 영어 단어 카드 3개)을 참고하세요.

## 구조

```
app/main.py                 FastAPI 앱, GET /health
tests/test_health.py        TestClient 기반 테스트
samples/cards.sample.json   샘플 카드
.github/workflows/ci.yml    push / PR 시 pytest 실행
```
