# study-link

카드 데이터를 검증·적재하고, 간격 반복(spaced repetition)으로 복습을 스케줄링하는 학습 API입니다.

> Built with Claude Duet. 이 레포는 Claude Duet과 함께 만들고 있습니다.

## 파이프라인 구조 (계획)

```
카드 데이터 → Pydantic 검증 → SQLite 적재 → 퀴즈 → FSRS 스케줄링 → 대시보드
```

| 단계 | 내용 | 상태 |
| --- | --- | --- |
| 1 | FastAPI 기본 구조, `/health`, 테스트, CI | ✅ |
| 2 | 카드 스키마 정의와 Pydantic 검증 | ✅ |
| 3 | SQLite 적재 (upsert) | ✅ |
| 4 | 퀴즈 API | ✅ |
| 5 | FSRS 기반 복습 스케줄링 | ⏳ |
| 6 | 학습 현황 대시보드 | ⏳ |

## 실행

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt

uvicorn app.main:app --reload   # http://127.0.0.1:8000/health, API 문서는 /docs
pytest
```

DB는 기본으로 프로젝트 폴더의 `study_link.db`(SQLite 파일, 레포에서 제외)를 씁니다. 다른 DB를 쓰려면 `DATABASE_URL`에 SQLAlchemy 접속 주소를 넣으면 됩니다.

## 데이터

- 실제 학습 데이터는 `data/` 폴더에 두며, `.gitignore`로 레포에서 제외합니다.
- 형식 예시는 `samples/cards.sample.json`, `samples/cards.sample.csv`(일반 영어 단어 카드 3개)를 참고하세요.
- CSV 열: `id, term, definition, keywords` (keywords는 `;`로 구분)
- `load_cards_csv()`는 행마다 검증해서, 통과한 카드와 실패한 행(행 번호·이유)을 나눠 돌려줍니다. 빈 값·공백만 있는 필드와 중복 id는 실패로 분류됩니다.
- `import_cards_csv()`는 검증을 통과한 카드만 SQLite `cards` 테이블에 넣습니다. `INSERT ... ON CONFLICT (id) DO UPDATE`(upsert)라서 같은 파일을 여러 번 적재해도 중복 없이 최신 값으로 갱신됩니다.

## 퀴즈 API

카드의 뜻(definition)을 보여 주고 단어(term)를 맞히는 방식입니다.

| 메서드 | 경로 | 요청 | 응답 |
| --- | --- | --- | --- |
| GET | `/quiz/next` | 없음 | `{card_id, definition, keywords}` (정답은 숨김) |
| POST | `/quiz/answer` | `{card_id, answer}` | `{correct, expected, review_id}` |

- 채점: 유니코드 NFC 정규화, 대소문자 무시(`casefold`), 앞뒤·중복 공백 정리 후 완전히 같으면 정답입니다.
- 답은 맞든 틀리든 `reviews` 테이블(card_id, answer, correct, answered_at)에 쌓입니다. 이 기록은 다음 단계의 FSRS 복습 스케줄링에 씁니다.
- 카드가 없거나 없는 `card_id`면 404를 돌려줍니다. `card_id`가 1보다 작거나 SQLite 정수 범위(2^63-1)를 넘으면 422로 거절합니다.

## 보안 점검

행정안전부·KISA 「소프트웨어 개발보안 가이드」(2021)와 OWASP Top 10:2025, CWE를 기준으로 점검합니다.

| 항목 | CWE | 적용 |
| --- | --- | --- |
| SQL 삽입 | CWE-89 | SQLAlchemy ORM 바인딩만 사용 |
| 하드코딩된 중요정보 | CWE-798 | DB 주소는 `DATABASE_URL` 환경변수, `.env`는 레포 제외 |
| 오류 메시지 정보 노출 | CWE-209 | debug 모드 끔, 500 응답에 내부 정보 없음 |
| 입력값 검증 | CWE-20, CWE-190 | `answer` 200자 제한, `card_id` 1 ~ 2^63-1 범위 |
| 취약한 의존성 | CWE-1104 | CI에서 `pip-audit`, Dependabot 주간 업데이트 |
| 코드 보안 점검 | - | CI에서 `bandit` 정적 분석 |
| 외부 액션 변조 | CWE-829 | GitHub Actions를 커밋 SHA로 고정, CI 권한 `contents: read` |

인증, 보안 헤더, 요청 크기 제한은 배포 단계에서 정합니다.

## 구조

```
app/main.py                 FastAPI 앱, GET /health, 시작 시 테이블 생성
app/cards.py                Card 모델(Pydantic), CSV 로더
app/db.py                   cards·reviews 테이블(SQLAlchemy 2.0), upsert 적재, 요청별 세션
app/quiz.py                 퀴즈 API (GET /quiz/next, POST /quiz/answer)
tests/test_health.py        TestClient 기반 테스트
tests/test_cards.py         카드 검증 테스트
tests/test_db.py            SQLite 적재·재적재 테스트
tests/test_quiz.py          퀴즈 출제·채점·기록 테스트
samples/cards.sample.json   샘플 카드
samples/cards.sample.csv    샘플 카드 (CSV)
.github/workflows/ci.yml    push / PR 시 pytest, pip-audit, bandit 실행
.github/dependabot.yml      pip·GitHub Actions 주간 업데이트
```
