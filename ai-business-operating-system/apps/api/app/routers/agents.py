from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import AuthContext, get_current_context, require_roles
from ..models import AgentConfig, Customer
from ..schemas import AgentExecute, AgentUpdate
from ..services.ai import agent_inventory, execute_agent
from ..services.knowledge import search_knowledge
from ..utils import as_dict, audit

router = APIRouter(prefix="/api", tags=["agents"])
owner_writer = require_roles("owner")


@router.get("/agents")
def list_agents(context: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    return agent_inventory(db, context.business.id)


@router.patch("/agents/{agent_key}")
def update_agent(agent_key: str, payload: AgentUpdate, context: AuthContext = Depends(owner_writer), db: Session = Depends(get_db)):
    if payload.mode not in {"autonomous", "approval", "draft", "disabled"}:
        raise HTTPException(status_code=422, detail="Invalid agent mode")
    config = db.scalar(select(AgentConfig).where(AgentConfig.business_id == context.business.id, AgentConfig.key == agent_key))
    if not config:
        raise HTTPException(status_code=404, detail="Agent not found")
    config.mode = payload.mode
    config.enabled = payload.enabled
    config.permissions = payload.permissions or config.permissions
    audit(db, context.business.id, context.user.id, "agent.updated", "agent", agent_key, {"mode": config.mode, "enabled": config.enabled})
    db.commit()
    return as_dict(config)


@router.post("/agents/{agent_key}/execute")
def run_agent(agent_key: str, payload: AgentExecute, context: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    if context.business.ai_mode == "disabled":
        raise HTTPException(status_code=403, detail="AI operations are disabled")
    try:
        result = execute_agent(db, context, agent_key, payload.input, payload.customer_id)
    except PermissionError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error
    audit(db, context.business.id, context.user.id, "agent.executed", "agent", agent_key, {"customer_id": payload.customer_id, "provider_used": result["provider_used"]})
    db.commit()
    return result


@router.get("/memory")
def search_memory(context: AuthContext = Depends(get_current_context), db: Session = Depends(get_db), query: str = Query(default="", max_length=500)):
    sources = search_knowledge(db, context.business.id, query)
    customers = []
    if query:
        pattern = f"%{query}%"
        records = db.scalars(
            select(Customer).where(
                Customer.business_id == context.business.id,
                Customer.notes.ilike(pattern) | Customer.name.ilike(pattern)
            ).limit(10)
        ).all()
        customers = [as_dict(record) for record in records]
    return {"sources": sources, "customers": customers}
