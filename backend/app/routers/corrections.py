import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from ..ai import factory
from ..config import settings
from ..database import get_db
from ..models import Correction, Message
from ..schemas import CorrectionRead
from ..services.correction import MessageGone, correct_message

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["corrections"])


@router.get("/corrections", response_model=list[CorrectionRead])
def list_corrections(limit: int = Query(default=100, ge=1, le=500), db: Session = Depends(get_db)):
    stmt = (select(Correction).order_by(Correction.id.desc()).limit(limit)
            .options(selectinload(Correction.items), joinedload(Correction.message).selectinload(Message.vocabulary)))
    return db.scalars(stmt).all()


@router.post("/messages/{message_id}/correction", response_model=CorrectionRead)
async def create_correction(message_id: int, db: Session = Depends(get_db)):
    message = db.get(Message, message_id)
    if not message:
        raise HTTPException(status_code=404, detail="Message not found")
    if message.role != "user":
        raise HTTPException(status_code=400, detail="Only your own messages can be corrected")
    try:
        return await correct_message(db, factory.get_provider(), message)
    except MessageGone as exc:
        raise HTTPException(status_code=404, detail="Message not found") from exc
    except Exception as exc:
        logger.exception("Correction with AI provider '%s' failed", settings.ai_provider)
        raise HTTPException(status_code=502, detail=str(exc) or "The AI request failed.") from exc
