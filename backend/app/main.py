import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, Depends, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session, selectinload
from sqlalchemy import func, select

from .backup import BackupError, create_backup, restore_backup
from .database import SessionLocal, get_db
from .migrate import prepare_import, upgrade_database
from .models import Conversation, Correction, Message
from .routers import corrections, vocabulary
from .schemas import ConversationCreate, ConversationRead, ConversationRename, ConversationSummary, ConversationTitle, MessageCreate, MessageExchange
from .services import coach, titles
from .services.anki_sync import AnkiSync, keep_in_sync
from .ai.factory import get_provider
from .config import settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)

upgrade_database(settings.resolved_database_path, settings.data_dir / "backups")


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.anki = AnkiSync(settings.anki_connect_url, settings.data_dir / "anki") if settings.anki_auto_sync else None
    task = asyncio.create_task(keep_in_sync(app.state.anki, SessionLocal)) if app.state.anki else None
    yield
    if task:
        task.cancel()


app = FastAPI(title="Language Coach API", version="0.2.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
app.include_router(corrections.router)
app.include_router(vocabulary.router)

@app.get("/api/health")
def health():
    return {"status": "ok", "provider": settings.ai_provider}

@app.get("/api/conversations", response_model=list[ConversationSummary])
def list_conversations(db: Session = Depends(get_db)):
    count = select(func.count(Message.id)).where(Message.conversation_id == Conversation.id).scalar_subquery()
    stmt = select(Conversation.id, Conversation.title, Conversation.created_at, Conversation.updated_at,
                  count.label("message_count")).order_by(Conversation.updated_at.desc())
    return db.execute(stmt).all()

@app.post("/api/conversations", response_model=ConversationRead)
def create_conversation(payload: ConversationCreate, db: Session = Depends(get_db)):
    item = Conversation(title=payload.title)
    db.add(item); db.commit(); db.refresh(item)
    return item

@app.get("/api/conversations/{conversation_id}", response_model=ConversationRead)
def get_conversation(conversation_id: int, db: Session = Depends(get_db)):
    stmt = select(Conversation).where(Conversation.id == conversation_id).options(
        selectinload(Conversation.messages).options(
            selectinload(Message.correction).selectinload(Correction.items), selectinload(Message.vocabulary)))
    item = db.scalar(stmt)
    if not item:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return item

@app.patch("/api/conversations/{conversation_id}", response_model=ConversationTitle)
def rename_conversation(conversation_id: int, payload: ConversationRename, db: Session = Depends(get_db)):
    item = db.get(Conversation, conversation_id)
    if not item:
        raise HTTPException(status_code=404, detail="Conversation not found")
    item.title = payload.title
    db.commit()
    return item

@app.post("/api/conversations/{conversation_id}/title", response_model=ConversationTitle)
async def ensure_conversation_title(conversation_id: int, db: Session = Depends(get_db)):
    """Generate a title if the conversation still has the default one."""
    item = db.get(Conversation, conversation_id)
    if item:
        try:
            item = await titles.ensure_title(db, get_provider(), item)
        except Exception as exc:
            logger.exception("Title with AI provider '%s' failed", settings.ai_provider)
            raise HTTPException(status_code=502, detail=str(exc) or "The AI request failed.") from exc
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
    history = coach.recent_context(item.messages, settings.ai_context_messages)
    db.rollback()  # Do not keep a transaction open while waiting for the AI.
    try:
        answer = await coach.answer(get_provider(), history, content)
    except Exception as exc:
        logger.exception("AI provider '%s' failed", settings.ai_provider)
        raise HTTPException(status_code=502, detail=str(exc) or "The AI request failed.") from exc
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
        safety_backup = restore_backup(file.file, settings.resolved_database_path, settings.data_dir / "backups", prepare_import)
    except BackupError as exc:
        logger.warning("Import rejected: %s", exc)
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"status": "imported",
            "message": f"Backup imported. Your previous data was saved as data/backups/{safety_backup.name}."}
