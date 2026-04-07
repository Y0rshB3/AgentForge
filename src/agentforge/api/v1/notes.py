from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agentforge.api.deps import get_db
from agentforge.auth.deps import require_auth
from agentforge.auth.jwt import TokenPayload
from agentforge.db.models.note import Note

router = APIRouter(prefix="/notes", tags=["notes"])


class NoteCreate(BaseModel):
    title: str
    content: str = ""
    project_id: UUID | None = None
    pinned: bool = False


class NoteUpdate(BaseModel):
    title: str | None = None
    content: str | None = None
    pinned: bool | None = None


class NoteResponse(BaseModel):
    id: UUID
    user_id: UUID
    project_id: UUID | None
    title: str
    content: str
    pinned: bool
    model_config = {"from_attributes": True}



@router.post("/", response_model=NoteResponse, status_code=201)
async def create_note(payload: NoteCreate, db: AsyncSession = Depends(get_db),
    user: TokenPayload = Depends(require_auth),
):
    note = Note(user_id=user.sub, title=payload.title, content=payload.content,
                project_id=payload.project_id, pinned=payload.pinned)
    db.add(note)
    await db.commit()
    await db.refresh(note)
    return note


@router.get("/", response_model=list[NoteResponse])
async def list_notes(project_id: UUID | None = None, db: AsyncSession = Depends(get_db),
    user: TokenPayload = Depends(require_auth),
):
    query = select(Note).where(Note.user_id == user.sub)
    if project_id:
        query = query.where(Note.project_id == project_id)
    result = await db.execute(query.order_by(Note.pinned.desc(), Note.updated_at.desc()))
    return result.scalars().all()


@router.get("/{note_id}", response_model=NoteResponse)
async def get_note(note_id: UUID, db: AsyncSession = Depends(get_db),
    user: TokenPayload = Depends(require_auth),
):
    result = await db.execute(select(Note).where(Note.id == note_id, Note.user_id == user.sub))
    note = result.scalar_one_or_none()
    if not note:
        raise HTTPException(404, "Note not found")
    return note


@router.put("/{note_id}", response_model=NoteResponse)
async def update_note(note_id: UUID, payload: NoteUpdate, db: AsyncSession = Depends(get_db),
    user: TokenPayload = Depends(require_auth),
):
    result = await db.execute(select(Note).where(Note.id == note_id, Note.user_id == user.sub))
    note = result.scalar_one_or_none()
    if not note:
        raise HTTPException(404, "Note not found")
    if payload.title is not None:
        note.title = payload.title
    if payload.content is not None:
        note.content = payload.content
    if payload.pinned is not None:
        note.pinned = payload.pinned
    await db.commit()
    await db.refresh(note)
    return note


@router.delete("/{note_id}", status_code=204)
async def delete_note(note_id: UUID, db: AsyncSession = Depends(get_db),
    user: TokenPayload = Depends(require_auth),
):
    result = await db.execute(select(Note).where(Note.id == note_id, Note.user_id == user.sub))
    note = result.scalar_one_or_none()
    if not note:
        raise HTTPException(404, "Note not found")
    await db.delete(note)
    await db.commit()
