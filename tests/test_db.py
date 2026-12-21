"""Load tests against a real SQLite database file in pytest's tmp_path."""

from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.cards import Card
from app.db import CardRecord, create_tables, get_engine, import_cards_csv, upsert_cards

SAMPLE = Path(__file__).resolve().parent.parent / "samples" / "cards.sample.csv"


@pytest.fixture
def engine(tmp_path):
    engine = get_engine(f"sqlite:///{tmp_path / 'test.db'}")
    create_tables(engine)
    yield engine
    engine.dispose()


def count_cards(engine) -> int:
    with Session(engine) as session:
        return session.scalar(select(func.count()).select_from(CardRecord))


def get_card(engine, card_id: int) -> CardRecord:
    with Session(engine) as session:
        return session.get(CardRecord, card_id)


def test_import_writes_valid_cards(engine):
    result = import_cards_csv(SAMPLE, engine)

    assert result.errors == []
    assert count_cards(engine) == 3
    card = get_card(engine, 1)
    assert card.term == "ephemeral"
    assert card.keywords == ["brief", "temporary"]


def test_reimport_does_not_create_duplicates(engine):
    import_cards_csv(SAMPLE, engine)
    import_cards_csv(SAMPLE, engine)

    assert count_cards(engine) == 3


def test_upsert_updates_existing_card(engine):
    import_cards_csv(SAMPLE, engine)

    changed = Card(id=1, term="ephemeral", definition="Short-lived.", keywords="fleeting")
    upsert_cards(engine, [changed])

    assert count_cards(engine) == 3
    card = get_card(engine, 1)
    assert card.definition == "Short-lived."
    assert card.keywords == ["fleeting"]


def test_invalid_rows_are_not_written(engine, tmp_path):
    path = tmp_path / "cards.csv"
    path.write_text(
        "id,term,definition,keywords\n"
        "1,ephemeral,Lasting for a very short time.,brief\n"
        "2,,Missing term.,\n",
        encoding="utf-8",
    )

    result = import_cards_csv(path, engine)

    assert [error.row for error in result.errors] == [3]
    assert count_cards(engine) == 1
    assert get_card(engine, 2) is None
