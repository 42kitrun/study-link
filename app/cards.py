"""Card schema and CSV loader.

Each row is validated with Pydantic. Valid rows become ``Card`` objects;
invalid rows are collected with their CSV line number and the reason,
so bad data can be fixed without stopping the whole load.
"""

import csv
from pathlib import Path
from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    field_validator,
)

NonEmptyStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Card(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: int = Field(gt=0)
    term: NonEmptyStr
    definition: NonEmptyStr
    keywords: list[NonEmptyStr] = []

    @field_validator("keywords", mode="before")
    @classmethod
    def split_keywords(cls, value: object) -> object:
        # CSV cells hold keywords as "a; b; c"
        if isinstance(value, str):
            return [part.strip() for part in value.split(";") if part.strip()]
        if value is None:
            return []
        return value


class RowError(BaseModel):
    row: int
    reason: str


class LoadResult(BaseModel):
    cards: list[Card]
    errors: list[RowError]


def _format_errors(exc: ValidationError) -> str:
    return "; ".join(
        f"{'.'.join(str(part) for part in err['loc'])}: {err['msg']}"
        for err in exc.errors()
    )


def load_cards_csv(path: str | Path) -> LoadResult:
    """Read a CSV file and split its rows into valid cards and row errors.

    ``row`` is the line number in the file (the header is line 1).
    """
    cards: list[Card] = []
    errors: list[RowError] = []
    seen_ids: dict[int, int] = {}

    # utf-8-sig drops the BOM that spreadsheet exports often add
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for raw in reader:
            row = reader.line_num
            try:
                card = Card.model_validate(raw)
            except ValidationError as exc:
                errors.append(RowError(row=row, reason=_format_errors(exc)))
                continue

            if card.id in seen_ids:
                errors.append(
                    RowError(
                        row=row,
                        reason=f"id: duplicate id {card.id} (first seen at row {seen_ids[card.id]})",
                    )
                )
                continue

            seen_ids[card.id] = row
            cards.append(card)

    return LoadResult(cards=cards, errors=errors)
