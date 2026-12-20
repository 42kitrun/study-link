from pathlib import Path

from app.cards import load_cards_csv

SAMPLE = Path(__file__).resolve().parent.parent / "samples" / "cards.sample.csv"
HEADER = "id,term,definition,keywords\n"


def write_csv(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "cards.csv"
    path.write_text(HEADER + body, encoding="utf-8")
    return path


def test_sample_loads_without_errors():
    result = load_cards_csv(SAMPLE)

    assert result.errors == []
    assert [card.id for card in result.cards] == [1, 2, 3]
    assert result.cards[0].term == "ephemeral"
    assert result.cards[0].keywords == ["brief", "temporary"]


def test_empty_or_blank_field_is_rejected(tmp_path):
    path = write_csv(
        tmp_path,
        "1,ephemeral,Lasting for a very short time.,brief\n"
        "2,,Missing term.,\n"
        "3,resilient,   ,tough\n",
    )

    result = load_cards_csv(path)

    assert [card.id for card in result.cards] == [1]
    assert [error.row for error in result.errors] == [3, 4]
    assert result.errors[0].reason.startswith("term:")
    assert result.errors[1].reason.startswith("definition:")


def test_duplicate_id_is_rejected(tmp_path):
    path = write_csv(
        tmp_path,
        "1,ephemeral,Lasting for a very short time.,brief\n"
        "1,meticulous,Very careful and precise.,careful\n",
    )

    result = load_cards_csv(path)

    assert [card.term for card in result.cards] == ["ephemeral"]
    assert len(result.errors) == 1
    assert result.errors[0].row == 3
    assert "duplicate id 1" in result.errors[0].reason
