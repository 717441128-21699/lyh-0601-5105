from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user, require_role
from app.models.user import User, UserRole
from app.models.ticket import TicketType, TicketStatus, TicketPriority
from app.schemas.ticket import (
    TicketResponse, TicketCreate, TicketUpdate, TicketListResponse,
    TicketApprovalRequest
)
from app.services.ticket_service import TicketService

router = APIRouter(prefix="/tickets", tags=["工单管理"])


@router.get("", response_model=TicketListResponse)
async def list_tickets(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    ticket_type: Optional[TicketType] = None,
    status: Optional[TicketStatus] = None,
    priority: Optional[TicketPriority] = None,
    device_id: Optional[int] = None,
    assignee_id: Optional[int] = None,
    search: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    service = TicketService(db)
    creator_id = None if current_user.role in [UserRole.ADMIN, UserRole.MANAGER] else current_user.id

    total, tickets = await service.list_tickets(
        skip=skip, limit=limit, ticket_type=ticket_type,
        status=status, priority=priority, device_id=device_id,
        creator_id=creator_id, assignee_id=assignee_id, search=search
    )
    return TicketListResponse(
        total=total,
        items=[TicketResponse.model_validate(t) for t in tickets]
    )


@router.get("/stats/summary")
async def get_ticket_stats(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    service = TicketService(db)
    return await service.get_statistics()


@router.get("/{ticket_id}", response_model=TicketResponse)
async def get_ticket(
    ticket_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    service = TicketService(db)
    ticket = await service.get_by_id(ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="工单不存在")
    return TicketResponse.model_validate(ticket)


@router.post("", response_model=TicketResponse, status_code=201)
async def create_ticket(
    data: TicketCreate,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.MANAGER, UserRole.ENGINEER)),
    db: AsyncSession = Depends(get_db)
):
    service = TicketService(db)
    try:
        ticket = await service.create(data, current_user)
        return TicketResponse.model_validate(ticket)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.put("/{ticket_id}", response_model=TicketResponse)
async def update_ticket(
    ticket_id: int,
    data: TicketUpdate,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.MANAGER, UserRole.ENGINEER)),
    db: AsyncSession = Depends(get_db)
):
    service = TicketService(db)
    ticket = await service.update(ticket_id, data, current_user)
    if not ticket:
        raise HTTPException(status_code=404, detail="工单不存在")
    return TicketResponse.model_validate(ticket)


@router.post("/{ticket_id}/approve", response_model=TicketResponse)
async def approve_ticket(
    ticket_id: int,
    data: TicketApprovalRequest,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.MANAGER)),
    db: AsyncSession = Depends(get_db)
):
    service = TicketService(db)
    try:
        if data.action == "approved":
            ticket = await service.approve(ticket_id, current_user, data.comment)
        elif data.action == "rejected":
            ticket = await service.reject(ticket_id, current_user, data.comment)
        else:
            raise HTTPException(status_code=400, detail="无效的审批操作")

        if not ticket:
            raise HTTPException(status_code=404, detail="工单不存在")
        return TicketResponse.model_validate(ticket)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{ticket_id}/rollback")
async def execute_rollback(
    ticket_id: int,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.MANAGER, UserRole.ENGINEER)),
    db: AsyncSession = Depends(get_db)
):
    service = TicketService(db)
    success, error = await service.execute_rollback(ticket_id, current_user)
    if not success:
        return {"success": False, "error": error}
    return {"success": True, "message": "回滚执行成功"}


@router.post("/{ticket_id}/close", response_model=TicketResponse)
async def close_ticket(
    ticket_id: int,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.MANAGER)),
    db: AsyncSession = Depends(get_db)
):
    service = TicketService(db)
    ticket = await service.close(ticket_id, current_user)
    if not ticket:
        raise HTTPException(status_code=404, detail="工单不存在")
    return TicketResponse.model_validate(ticket)
