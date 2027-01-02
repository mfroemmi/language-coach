import logging

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..ai import factory
from ..config import settings
from ..database import get_db
from ..models import Vocabulary, utc_now
from ..schemas import AnkiStatus, LookupCreate, LookupRead, ReviewCreate, VocabularyRead, VocabularyWrite
from ..services import vocabulary as service
from ..services.anki_export import build_deck
from ..services.lookup import UnknownTerm, look_up

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/vocabulary", tags=["vocabulary"])


def get_word(word_id: int, db: Session = Depends(get_db)) -> Vocabulary:
    word = db.get(Vocabulary, word_id)
    if not word:
        raise HTTPException(status_code=404, detail="Word not found")
    return word


@router.get("", response_model=list[VocabularyRead])
def list_words(due: bool = False, db: Session = Depends(get_db)):
    if due:
        stmt = select(Vocabulary).where(Vocabulary.due_at <= utc_now()).order_by(Vocabulary.due_at, Vocabulary.id)
    else:
        stmt = select(Vocabulary).order_by(Vocabulary.id.desc())
    return db.scalars(stmt).all()


@router.get("/anki")
def export_anki_deck(db: Session = Depends(get_db)):
    words = db.scalars(select(Vocabulary).order_by(Vocabulary.id)).all()
    if not words:
        raise HTTPException(status_code=404, detail="There are no words to export yet.")
    return Response(build_deck(words), media_type="application/octet-stream",
                    headers={"Content-Disposition": 'attachment; filename="language-coach.apkg"'})


@router.get("/anki/status", response_model=AnkiStatus)
def anki_status(request: Request, db: Session = Depends(get_db)):
    """Tell whether new words still wait for their automatic transfer to Anki."""
    anki = request.app.state.anki
    if not anki:
        return AnkiStatus(enabled=False)
    return AnkiStatus(enabled=True, pending=len(anki.pending(db)), problem=anki.problem)


@router.post("", response_model=VocabularyRead, status_code=201)
def create_word(payload: VocabularyWrite, db: Session = Depends(get_db)):
    try:
        return service.add_word(db, **payload.model_dump())
    except service.DuplicateWord as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/lookup", response_model=LookupRead)
async def look_up_word(payload: LookupCreate, db: Session = Depends(get_db)):
    """Explain an English word. Nothing is saved, so the learner can check the entry first."""
    try:
        entry = await look_up(factory.get_provider(), payload.term, payload.sentence)
    except UnknownTerm as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Lookup with AI provider '%s' failed", settings.ai_provider)
        raise HTTPException(status_code=502, detail=str(exc) or "The AI request failed.") from exc
    return LookupRead(**entry.model_dump(exclude={"is_english", "expression"}),
                      is_saved=service.find_word(db, entry.english) is not None)


@router.put("/{word_id}", response_model=VocabularyRead)
def update_word(payload: VocabularyWrite, word: Vocabulary = Depends(get_word), db: Session = Depends(get_db)):
    try:
        return service.update_word(db, word, **payload.model_dump())
    except service.DuplicateWord as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.delete("/{word_id}", status_code=204)
def delete_word(word: Vocabulary = Depends(get_word), db: Session = Depends(get_db)):
    db.delete(word)
    db.commit()


@router.post("/{word_id}/review", response_model=VocabularyRead)
def review_word(payload: ReviewCreate, word: Vocabulary = Depends(get_word), db: Session = Depends(get_db)):
    return service.review_word(db, word, payload.rating)
