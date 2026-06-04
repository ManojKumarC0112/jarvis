from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from app.database import get_db
from app.models.approval import Approval
from pydantic import BaseModel

router = APIRouter(prefix="/approvals", tags=["approvals"])

class ApprovalResolveRequest(BaseModel):
    action: str  # "approve" or "reject"
    reason: str | None = None

@router.get("")
async def get_pending_approvals(db: AsyncSession = Depends(get_db)):
    query = await db.execute(select(Approval).filter(Approval.status == "pending").order_by(Approval.created_at.desc()))
    return query.scalars().all()

@router.post("/{id}/resolve")
async def resolve_approval(id: UUID, payload: ApprovalResolveRequest, db: AsyncSession = Depends(get_db)):
    query = await db.execute(select(Approval).filter(Approval.id == id))
    approval = query.scalar_one_or_none()
    
    if not approval:
        raise HTTPException(status_code=404, detail="Approval not found")
        
    if approval.status != "pending":
        raise HTTPException(status_code=400, detail=f"Approval is already {approval.status}")
        
    if payload.action == "approve":
        approval.status = "approved"
    elif payload.action == "reject":
        approval.status = "rejected"
    else:
        raise HTTPException(status_code=400, detail="Invalid action, must be 'approve' or 'reject'")
        
    await db.commit()
    
    # In a full system, resolving an approval should dispatch an event to resume the task
    # For now, it just updates the state.
    return approval
