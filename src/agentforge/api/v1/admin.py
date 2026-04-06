"""Admin panel API — solo accesible por usuarios con rol admin."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agentforge.api.deps import get_db
from agentforge.db.models.global_model import GlobalModel
from agentforge.db.models.support_ticket import SupportTicket, TicketStatus
from agentforge.db.models.user import User

router = APIRouter(prefix="/admin", tags=["admin"])


# --- Global Models ---

class ModelCreate(BaseModel):
    provider: str
    model_id: str
    display_name: str
    max_context: int = 200000
    cost_per_1m_tokens: float = 0.0


class ModelResponse(BaseModel):
    id: UUID
    provider: str
    model_id: str
    display_name: str
    max_context: int
    is_active: bool
    cost_per_1m_tokens: float
    model_config = {"from_attributes": True}


@router.get("/models", response_model=list[ModelResponse])
async def list_models(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(GlobalModel).order_by(GlobalModel.provider, GlobalModel.display_name))
    return result.scalars().all()


@router.post("/models", response_model=ModelResponse, status_code=201)
async def create_model(payload: ModelCreate, db: AsyncSession = Depends(get_db)):
    model = GlobalModel(
        provider=payload.provider, model_id=payload.model_id,
        display_name=payload.display_name, max_context=payload.max_context,
        cost_per_1m_tokens=payload.cost_per_1m_tokens,
    )
    db.add(model)
    await db.commit()
    await db.refresh(model)
    return model


@router.put("/models/{model_id}/toggle")
async def toggle_model(model_id: UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(GlobalModel).where(GlobalModel.id == model_id))
    model = result.scalar_one_or_none()
    if not model:
        raise HTTPException(404, "Model not found")
    model.is_active = not model.is_active
    await db.commit()
    return {"model_id": str(model_id), "is_active": model.is_active}


@router.delete("/models/{model_id}", status_code=204)
async def delete_model(model_id: UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(GlobalModel).where(GlobalModel.id == model_id))
    model = result.scalar_one_or_none()
    if not model:
        raise HTTPException(404, "Model not found")
    await db.delete(model)
    await db.commit()


# --- Users ---

class UserAdminResponse(BaseModel):
    id: UUID
    email: str
    name: str
    role: str
    is_active: bool
    model_config = {"from_attributes": True}


@router.get("/users", response_model=list[UserAdminResponse])
async def list_users(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).order_by(User.created_at.desc()))
    return result.scalars().all()


@router.put("/users/{user_id}/ban")
async def toggle_ban(user_id: UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(404, "User not found")
    user.is_active = not user.is_active
    await db.commit()
    return {"user_id": str(user_id), "is_active": user.is_active}


@router.put("/users/{user_id}/role")
async def change_role(user_id: UUID, role: str, db: AsyncSession = Depends(get_db)):
    from agentforge.db.models.user import UserRole
    if role not in [r.value for r in UserRole]:
        raise HTTPException(400, f"Invalid role: {role}")
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(404, "User not found")
    user.role = UserRole(role)
    await db.commit()
    return {"user_id": str(user_id), "role": role}


# --- Support Tickets ---

class TicketResponse(BaseModel):
    id: UUID
    user_id: UUID
    subject: str
    message: str
    status: TicketStatus
    admin_response: str | None
    model_config = {"from_attributes": True}


@router.get("/support", response_model=list[TicketResponse])
async def list_tickets(status: TicketStatus | None = None, db: AsyncSession = Depends(get_db)):
    query = select(SupportTicket)
    if status:
        query = query.where(SupportTicket.status == status)
    result = await db.execute(query.order_by(SupportTicket.created_at.desc()))
    return result.scalars().all()


@router.put("/support/{ticket_id}/respond")
async def respond_ticket(ticket_id: UUID, response: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(SupportTicket).where(SupportTicket.id == ticket_id))
    ticket = result.scalar_one_or_none()
    if not ticket:
        raise HTTPException(404, "Ticket not found")
    ticket.admin_response = response
    ticket.status = TicketStatus.RESOLVED
    await db.commit()
    return {"ticket_id": str(ticket_id), "status": "resolved"}
