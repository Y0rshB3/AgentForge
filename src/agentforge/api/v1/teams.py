from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agentforge.api.deps import get_db
from agentforge.auth.deps import require_auth
from agentforge.auth.jwt import TokenPayload
from agentforge.db.models.team import Team, TeamMember, TeamRole

router = APIRouter(prefix="/teams", tags=["teams"])


class TeamCreate(BaseModel):
    name: str


class TeamMemberAdd(BaseModel):
    user_id: UUID
    role: TeamRole = TeamRole.MEMBER


class TeamResponse(BaseModel):
    id: UUID
    name: str
    owner_id: UUID
    members: list[dict] = []
    model_config = {"from_attributes": True}


@router.post("/", response_model=TeamResponse, status_code=201)
async def create_team(payload: TeamCreate, db: AsyncSession = Depends(get_db),
    user: TokenPayload = Depends(require_auth),
):
    team = Team(name=payload.name, owner_id=user.sub)
    db.add(team)
    await db.commit()
    # Add owner as member
    member = TeamMember(team_id=team.id, user_id=user.sub, role=TeamRole.OWNER)
    db.add(member)
    await db.commit()
    await db.refresh(team)
    return team


@router.get("/", response_model=list[TeamResponse])
async def list_teams(db: AsyncSession = Depends(get_db),
    user: TokenPayload = Depends(require_auth),
):
    result = await db.execute(
        select(Team).join(TeamMember).where(TeamMember.user_id == user.sub)
    )
    return result.scalars().all()


@router.post("/{team_id}/members")
async def add_member(team_id: UUID, payload: TeamMemberAdd, db: AsyncSession = Depends(get_db),
    user: TokenPayload = Depends(require_auth),
):
    result = await db.execute(select(Team).where(Team.id == team_id))
    team = result.scalar_one_or_none()
    if not team:
        raise HTTPException(404, "Team not found")
    if team.owner_id != user.sub:
        raise HTTPException(403, "Only team owner can add members")
    member = TeamMember(team_id=team_id, user_id=payload.user_id, role=payload.role)
    db.add(member)
    await db.commit()
    return {"message": "Member added", "team_id": str(team_id)}


@router.delete("/{team_id}/members/{user_id}", status_code=204)
async def remove_member(team_id: UUID, user_id: UUID, db: AsyncSession = Depends(get_db),
    user: TokenPayload = Depends(require_auth),
):
    # Verify ownership
    team_result = await db.execute(select(Team).where(Team.id == team_id))
    team = team_result.scalar_one_or_none()
    if not team:
        raise HTTPException(404, "Team not found")
    if team.owner_id != user.sub:
        raise HTTPException(403, "Only team owner can remove members")
    result = await db.execute(
        select(TeamMember).where(TeamMember.team_id == team_id, TeamMember.user_id == user_id)
    )
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(404, "Member not found")
    await db.delete(member)
    await db.commit()
