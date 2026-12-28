from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZipFile, ZIP_DEFLATED

from fastapi import FastAPI, Depends, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session, selectinload
from sqlalchemy import select

from .database import Base, engine, get_db
from .models import Conversation, Message
from .schemas import ConversationCreate, ConversationRead, MessageCreate
from .ai.factory import get_provider
from .config import settings

Base.metadata.create_all(bind=engine)
app = FastAPI(title="Language Coach API", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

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

@app.post("/api/conversations/{conversation_id}/messages")
async def send_message(conversation_id: int, payload: MessageCreate, db: Session = Depends(get_db)):
    item = db.get(Conversation, conversation_id)
    if not item:
        raise HTTPException(status_code=404, detail="Conversation not found")
    content = payload.content.strip()
    if not content:
        raise HTTPException(status_code=400, detail="Message cannot be empty")
    user_msg = Message(conversation_id=conversation_id, role="user", content=content)
    db.add(user_msg); db.commit(); db.refresh(user_msg)
    history = db.scalars(select(Message).where(Message.conversation_id == conversation_id).order_by(Message.created_at)).all()
    try:
        answer = await get_provider().reply([{"role": m.role, "content": m.content} for m in history])
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"AI provider error: {exc}") from exc
    assistant_msg = Message(conversation_id=conversation_id, role="assistant", content=answer)
    item.updated_at = datetime.now(timezone.utc)
    db.add(assistant_msg); db.commit(); db.refresh(assistant_msg)
    return {"user_message": user_msg, "assistant_message": assistant_msg}

@app.get("/api/project/export")
def export_project():
    db_path = settings.resolved_database_path
    if not db_path.exists():
        raise HTTPException(status_code=404, detail="Database does not exist yet")
    export_dir = db_path.parent.parent / "exports"
    export_dir.mkdir(parents=True, exist_ok=True)
    archive_path = export_dir / f"language-coach-backup-{datetime.now().strftime('%Y%m%d-%H%M%S')}.zip"
    with ZipFile(archive_path, "w", ZIP_DEFLATED) as archive:
        archive.write(db_path, "data/database/language_coach.db")
        archive.writestr("backup-info.json", '{"format_version":1,"application":"Language Coach"}')
    return FileResponse(archive_path, filename=archive_path.name, media_type="application/zip")

@app.post("/api/project/import")
async def import_project(file: UploadFile = File(...)):
    if not file.filename or not file.filename.lower().endswith(".zip"):
        raise HTTPException(status_code=400, detail="Please upload a ZIP backup")
    db_path = settings.resolved_database_path
    temp_db = db_path.with_suffix(".import.tmp")
    try:
        with NamedTemporaryFile(suffix=".zip", delete=False) as tmp:
            tmp.write(await file.read())
            zip_path = Path(tmp.name)
        with ZipFile(zip_path) as archive:
            member = "data/database/language_coach.db"
            if member not in archive.namelist():
                raise HTTPException(status_code=400, detail="ZIP does not contain a Language Coach database")
            temp_db.write_bytes(archive.read(member))
        zip_path.unlink(missing_ok=True)
        # Stop the backend before importing to avoid replacing an open SQLite database.
        temp_db.replace(db_path)
        return {"status": "imported", "message": "Database imported. Restart the backend."}
    except HTTPException:
        raise
    except Exception as exc:
        temp_db.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=f"Invalid backup: {exc}") from exc
