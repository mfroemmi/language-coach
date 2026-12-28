import logging
from datetime import datetime, timezone

from fastapi import FastAPI, Depends, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session, selectinload
from sqlalchemy import select

from .backup import BackupError, create_backup, restore_backup
from .database import Base, engine, get_db
from .models import Conversation, Message
from .schemas import ConversationCreate, ConversationRead, MessageCreate, MessageExchange
from .ai.factory import get_provider
from .config import settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)

Base.metadata.create_all(bind=engine)
app = FastAPI(title="Language Coach API", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

def recent_context(messages: list[Message], limit: int) -> list[dict[str, str]]:
    """Return the latest messages, starting with a user message as AI providers expect."""
    recent = messages[-limit:] if limit > 0 else []
    while recent and recent[0].role != "user":
        recent = recent[1:]
    return [{"role": m.role, "content": m.content} for m in recent]

@app.get("/api/health")
def health():
    return {"status": "ok", "provider": settings.ai_provider}

@app.get("/api/conversations", response_model=list[ConversationRead])
def list_conversations(db: Session = Depends(get_db)):
    stmt = select(Conversation).options(selectinload(Conversation.messages)).order_by(Conversation.updated_at.desc())
    return db.scalars(stmt).all()

@app.post("/api/conversations", response_model=ConversationRead)
def create_conversation(payload: ConversationCreate, db: Session = Depends(get_db)):
    item = Conversation(title=payload.title)
    db.add(item); db.commit(); db.refresh(item)
    return item

@app.get("/api/conversations/{conversation_id}", response_model=ConversationRead)
def get_conversation(conversation_id: int, db: Session = Depends(get_db)):
    stmt = select(Conversation).where(Conversation.id == conversation_id).options(selectinload(Conversation.messages))
    item = db.scalar(stmt)
    if not item:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return item

@app.post("/api/conversations/{conversation_id}/messages", response_model=MessageExchange)
async def send_message(conversation_id: int, payload: MessageCreate, db: Session = Depends(get_db)):
    item = db.get(Conversation, conversation_id)
    if not item:
        raise HTTPException(status_code=404, detail="Conversation not found")
    content = payload.content.strip()
    if not content:
        raise HTTPException(status_code=400, detail="Message cannot be empty")
    user_msg = Message(conversation_id=conversation_id, role="user", content=content, created_at=datetime.now(timezone.utc))
    history = recent_context(item.messages, settings.ai_context_messages)
    db.rollback()  # Do not keep a transaction open while waiting for the AI.
    try:
        answer = await get_provider().reply([*history, {"role": "user", "content": content}])
    except Exception as exc:
        logger.exception("AI provider '%s' failed", settings.ai_provider)
        raise HTTPException(status_code=502, detail=f"AI provider error: {exc}") from exc
    assistant_msg = Message(conversation_id=conversation_id, role="assistant", content=answer)
    # An import may have replaced the data in the meantime.
    item = db.get(Conversation, conversation_id)
    if not item:
        raise HTTPException(status_code=404, detail="Conversation not found")
    item.updated_at = datetime.now(timezone.utc)
    # Both messages are stored together, so a failed request can be sent again without duplicates.
    db.add(user_msg); db.flush()
    db.add(assistant_msg); db.commit()
    return {"user_message": user_msg, "assistant_message": assistant_msg}

@app.get("/api/project/export")
def export_project():
    archive_path = create_backup(settings.resolved_database_path, settings.data_dir / "exports", "language-coach-backup")
    return FileResponse(archive_path, filename=archive_path.name, media_type="application/zip")

@app.post("/api/project/import")
def import_project(file: UploadFile = File(...)):
    if not file.filename or not file.filename.lower().endswith(".zip"):
        raise HTTPException(status_code=400, detail="Please upload a ZIP backup")
    try:
        safety_backup = restore_backup(file.file, settings.resolved_database_path, settings.data_dir / "backups")
    except BackupError as exc:
        logger.warning("Import rejected: %s", exc)
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    # Add tables that a backup from an older version does not have yet.
    Base.metadata.create_all(bind=engine)
    return {"status": "imported",
            "message": f"Backup imported. Your previous data was saved as data/backups/{safety_backup.name}."}
