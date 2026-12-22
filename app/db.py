"""SQLite storage for validated cards.

Only cards that pass ``load_cards_csv`` are written. Writes use
``INSERT ... ON CONFLICT (id) DO UPDATE`` (upsert), so running the same
load again updates existing rows instead of creating duplicates.

The database is chosen by URL, so moving to PostgreSQL later only means
changing ``DATABASE_URL`` (and installing a driver such as psycopg).
"""

import os
from collections.abc import Callable, Iterator, Sequence
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path

from sqlalchemy import JSON, DateTime, Engine, ForeignKey, Text, create_engine
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from app.cards import Card, LoadResult, load_cards_csv

DEFAULT_DATABASE_URL = "sqlite:///study_link.db"

# Both dialects support INSERT ... ON CONFLICT with the same API
_UPSERT_INSERTS: dict[str, Callable] = {
    "sqlite": sqlite.insert,
    "postgresql": postgresql.insert,
}


class Base(DeclarativeBase):
    pass


class CardRecord(Base):
    __tablename__ = "cards"

    # ids come from the source data, so the database must not generate them
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    term: Mapped[str] = mapped_column(Text)
    definition: Mapped[str] = mapped_column(Text)
    keywords: Mapped[list[str]] = mapped_column(JSON, default=list)

    def __repr__(self) -> str:
        return f"CardRecord(id={self.id!r}, term={self.term!r})"


def _utcnow() -> datetime:
    return datetime.now(UTC)


class ReviewRecord(Base):
    """One answer to one quiz question.

    Rows are only ever added, never updated, so the table is a full
    history of answers that a scheduler (FSRS) can read later.
    """

    __tablename__ = "reviews"

    id: Mapped[int] = mapped_column(primary_key=True)
    card_id: Mapped[int] = mapped_column(ForeignKey("cards.id"), index=True)
    answer: Mapped[str] = mapped_column(Text)
    correct: Mapped[bool]
    answered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    def __repr__(self) -> str:
        return f"ReviewRecord(id={self.id!r}, card_id={self.card_id!r}, correct={self.correct!r})"


def get_engine(url: str | None = None) -> Engine:
    """Create an engine from ``url``, ``DATABASE_URL``, or the local SQLite file."""
    return create_engine(url or os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL))


@lru_cache
def default_engine() -> Engine:
    """The app's shared engine, created once on first use."""
    return get_engine()


def create_tables(engine: Engine) -> None:
    Base.metadata.create_all(engine)


def get_session() -> Iterator[Session]:
    """FastAPI dependency: one Session per request, closed after the response."""
    with Session(default_engine()) as session:
        yield session


def upsert_cards(engine: Engine, cards: Sequence[Card]) -> int:
    """Insert cards, or update the row when the id already exists.

    Runs in one transaction: either every card is written or none is.
    Returns the number of cards written.
    """
    if not cards:
        return 0

    insert = _UPSERT_INSERTS[engine.dialect.name]
    stmt = insert(CardRecord).values([card.model_dump() for card in cards])
    stmt = stmt.on_conflict_do_update(
        index_elements=[CardRecord.id],
        set_={
            "term": stmt.excluded.term,
            "definition": stmt.excluded.definition,
            "keywords": stmt.excluded.keywords,
        },
    )

    with engine.begin() as conn:
        conn.execute(stmt)

    return len(cards)


def import_cards_csv(path: str | Path, engine: Engine) -> LoadResult:
    """Validate a CSV file and upsert only the valid cards.

    Invalid rows are returned in ``errors`` and are not written.
    """
    result = load_cards_csv(path)
    upsert_cards(engine, result.cards)
    return result
