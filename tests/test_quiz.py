"""Quiz API tests against a temporary SQLite file.

``get_session`` is swapped with ``app.dependency_overrides`` so the app
never touches the real database.
"""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import ReviewRecord, create_tables, get_engine, get_session, import_cards_csv
from app.main import app
from app.quiz import is_correct

SAMPLE = Path(__file__).resolve().parent.parent / "samples" / "cards.sample.csv"


def make_client(engine) -> TestClient:
    def override_get_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = override_get_session
    # No "with" block: lifespan (which creates the real DB file) does not run
    return TestClient(app)


@pytest.fixture
def engine(tmp_path):
    engine = get_engine(f"sqlite:///{tmp_path / 'test.db'}")
    create_tables(engine)
    yield engine
    app.dependency_overrides.clear()
    engine.dispose()


@pytest.fixture
def client(engine):
    import_cards_csv(SAMPLE, engine)
    return make_client(engine)


def reviews(engine) -> list[ReviewRecord]:
    with Session(engine) as session:
        return list(session.scalars(select(ReviewRecord)))


def test_question_hides_the_term(client):
    response = client.get("/quiz/next")

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"card_id", "definition", "keywords"}
    assert body["card_id"] in {1, 2, 3}


def test_correct_answer_ignores_case_and_spaces_and_is_recorded(client, engine):
    response = client.post("/quiz/answer", json={"card_id": 1, "answer": "  EPHEMERAL "})

    assert response.status_code == 200
    body = response.json()
    assert body["correct"] is True
    assert body["expected"] == "ephemeral"

    [review] = reviews(engine)
    assert review.id == body["review_id"]
    assert review.card_id == 1
    assert review.answer == "  EPHEMERAL "
    assert review.correct is True
    assert review.answered_at is not None


def test_wrong_answer_returns_expected_term(client, engine):
    response = client.post("/quiz/answer", json={"card_id": 2, "answer": "careful"})

    assert response.status_code == 200
    assert response.json()["correct"] is False
    assert response.json()["expected"] == "meticulous"
    assert [r.correct for r in reviews(engine)] == [False]


def test_unknown_card_is_404_and_not_recorded(client, engine):
    response = client.post("/quiz/answer", json={"card_id": 999, "answer": "anything"})

    assert response.status_code == 404
    assert reviews(engine) == []


def test_card_id_out_of_range_is_422_and_not_recorded(client, engine):
    response = client.post("/quiz/answer", json={"card_id": 2**63, "answer": "anything"})

    assert response.status_code == 422
    assert reviews(engine) == []


def test_empty_database_has_no_question(engine):
    client = make_client(engine)

    response = client.get("/quiz/next")

    assert response.status_code == 404


def test_unicode_forms_compare_equal():
    # "é" as one code point vs "e" + combining accent
    assert is_correct("caf\u00e9", "cafe\u0301")
