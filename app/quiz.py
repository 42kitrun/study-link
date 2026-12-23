"""Quiz API: show a card's definition and check the guessed term.

Every answer is stored in ``reviews`` so the review history can drive
spaced repetition later.
"""

import unicodedata
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import CardRecord, ReviewRecord, get_session

router = APIRouter(prefix="/quiz", tags=["quiz"])

SessionDep = Annotated[Session, Depends(get_session)]


class QuizQuestion(BaseModel):
    card_id: int
    definition: str
    keywords: list[str]


# SQLite stores INTEGER as a signed 64-bit value; larger ids would make
# the database driver raise instead of returning a clean 422
MAX_CARD_ID = 2**63 - 1


class AnswerIn(BaseModel):
    card_id: int = Field(gt=0, le=MAX_CARD_ID)
    answer: str = Field(max_length=200)


class AnswerResult(BaseModel):
    correct: bool
    expected: str
    review_id: int


def normalize(text: str) -> str:
    """Compare answers by meaning of the characters, not by case or spacing."""
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def is_correct(answer: str, term: str) -> bool:
    return normalize(answer) == normalize(term)


@router.get("/next", response_model=QuizQuestion)
def next_question(session: SessionDep) -> QuizQuestion:
    """Pick one random card and show its definition (the term stays hidden)."""
    card = session.scalars(select(CardRecord).order_by(func.random()).limit(1)).first()
    if card is None:
        raise HTTPException(status_code=404, detail="No cards loaded")
    return QuizQuestion(card_id=card.id, definition=card.definition, keywords=card.keywords)


@router.post("/answer", response_model=AnswerResult)
def submit_answer(body: AnswerIn, session: SessionDep) -> AnswerResult:
    """Check the guessed term, store the answer, and return the expected term."""
    card = session.get(CardRecord, body.card_id)
    if card is None:
        raise HTTPException(status_code=404, detail=f"Card {body.card_id} not found")

    review = ReviewRecord(
        card_id=card.id,
        answer=body.answer,
        correct=is_correct(body.answer, card.term),
    )
    session.add(review)
    session.commit()

    return AnswerResult(correct=review.correct, expected=card.term, review_id=review.id)
