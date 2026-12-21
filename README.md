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
| 2 | 카드 스키마 정의와 Pydantic 검증 | ✅ |
| 3 | PostgreSQL 적재 (upsert) | ✅ |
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

DB 테스트는 `DATABASE_URL`이 있을 때만 실행되고, 없으면 건너뜁니다. 로컬에서 돌리려면:

```bash
docker run -d --name study-link-db -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=study_link -p 5432:5432 postgres:16
export DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/study_link
pytest
```

## 데이터

- 실제 학습 데이터는 `data/` 폴더에 두며, `.gitignore`로 레포에서 제외합니다.
- 형식 예시는 `samples/cards.sample.json`, `samples/cards.sample.csv`(일반 영어 단어 카드 3개)를 참고하세요.
- CSV 열: `id, term, definition, keywords` (keywords는 `;`로 구분)
- `load_cards_csv()`는 행마다 검증해서, 통과한 카드와 실패한 행(행 번호·이유)을 나눠 돌려줍니다. 빈 값·공백만 있는 필드와 중복 id는 실패로 분류됩니다.
- `import_cards_csv()`는 검증을 통과한 카드만 PostgreSQL `cards` 테이블에 넣습니다. `INSERT ... ON CONFLICT (id) DO UPDATE`(upsert)라서 같은 파일을 여러 번 적재해도 중복 없이 최신 값으로 갱신됩니다.

## 구조

```
app/main.py                 FastAPI 앱, GET /health
app/cards.py                Card 모델(Pydantic), CSV 로더
app/db.py                   cards 테이블(SQLAlchemy 2.0), upsert 적재
tests/test_health.py        TestClient 기반 테스트
tests/test_cards.py         카드 검증 테스트
tests/test_db.py            PostgreSQL 적재·재적재 테스트
samples/cards.sample.json   샘플 카드
samples/cards.sample.csv    샘플 카드 (CSV)
.github/workflows/ci.yml    push / PR 시 PostgreSQL 서비스 컨테이너와 함께 pytest 실행
```
