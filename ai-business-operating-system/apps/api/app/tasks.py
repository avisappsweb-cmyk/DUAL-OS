from celery import Celery

from .config import get_settings

settings = get_settings()
celery_app = Celery(
    "aibios",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend
)
celery_app.conf.update(task_always_eager=settings.celery_task_always_eager, task_track_started=True)


@celery_app.task(name="aibios.run_workflow")
def run_workflow_task(run_id: str) -> None:
    from .services.automations import run_workflow

    run_workflow(run_id)


def enqueue_workflow(run_id: str) -> None:
    try:
        run_workflow_task.delay(run_id)
    except Exception:
        from .services.automations import run_workflow

        run_workflow(run_id)
