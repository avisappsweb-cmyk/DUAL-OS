from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import AuthContext, get_current_context, require_roles
from ..models import Automation, WorkflowRun
from ..schemas import AutomationUpsert, TriggerRequest
from ..services.automations import trigger_automations
from ..tasks import enqueue_workflow
from ..utils import as_dict, audit

router = APIRouter(prefix="/api/automations", tags=["automations"])
writer = require_roles("owner", "admin")


@router.get("")
def list_automations(context: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    return [as_dict(item) for item in db.scalars(select(Automation).where(Automation.business_id == context.business.id).order_by(Automation.created_at.desc())).all()]


@router.post("", status_code=201)
def create_automation(payload: AutomationUpsert, context: AuthContext = Depends(writer), db: Session = Depends(get_db)):
    automation = Automation(business_id=context.business.id, **payload.model_dump())
    db.add(automation)
    db.flush()
    audit(db, context.business.id, context.user.id, "automation.created", "automation", automation.id)
    db.commit()
    return as_dict(automation)


@router.get("/runs")
def list_runs(context: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    runs = db.scalars(select(WorkflowRun).where(WorkflowRun.business_id == context.business.id).order_by(WorkflowRun.created_at.desc()).limit(100)).all()
    return [as_dict(run) for run in runs]


@router.post("/trigger")
def trigger(payload: TriggerRequest, context: AuthContext = Depends(writer), db: Session = Depends(get_db)):
    runs = trigger_automations(db, context.business.id, payload.trigger_type, payload.payload)
    return {"status": "queued", "runs": [as_dict(run) for run in runs]}


@router.patch("/{automation_id}")
def update_automation(automation_id: str, payload: AutomationUpsert, context: AuthContext = Depends(writer), db: Session = Depends(get_db)):
    automation = db.get(Automation, automation_id)
    if not automation or automation.business_id != context.business.id:
        raise HTTPException(status_code=404, detail="Automation not found")
    for field, value in payload.model_dump().items():
        setattr(automation, field, value)
    db.commit()
    return as_dict(automation)


@router.delete("/{automation_id}")
def delete_automation(automation_id: str, context: AuthContext = Depends(require_roles("owner")), db: Session = Depends(get_db)):
    automation = db.get(Automation, automation_id)
    if not automation or automation.business_id != context.business.id:
        raise HTTPException(status_code=404, detail="Automation not found")
    db.delete(automation)
    db.commit()
    return {"status": "deleted"}


@router.post("/{automation_id}/run", status_code=202)
def run_automation(automation_id: str, payload: TriggerRequest, context: AuthContext = Depends(writer), db: Session = Depends(get_db)):
    automation = db.get(Automation, automation_id)
    if not automation or automation.business_id != context.business.id:
        raise HTTPException(status_code=404, detail="Automation not found")
    run = WorkflowRun(business_id=context.business.id, automation_id=automation.id, trigger_payload=payload.payload)
    db.add(run)
    db.flush()
    db.commit()
    enqueue_workflow(run.id)
    return as_dict(run)
