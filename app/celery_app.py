from celery import Celery

from app.config import get_settings

cfg = get_settings()

celery_app = Celery(
    "market_mart",
    broker=cfg.CELERY_BROKER_URL,
    backend=cfg.CELERY_RESULT_BACKEND,
)

celery_app.conf.update(
    task_always_eager=cfg.CELERY_TASK_ALWAYS_EAGER,
    task_eager_propagates=cfg.CELERY_TASK_EAGER_PROPAGATES,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    task_track_started=True,
    task_time_limit=120,
    task_soft_time_limit=100,
    worker_prefetch_multiplier=1,
)

celery_app.conf.beat_schedule = {
    "reconcile-pending-mpesa-transactions": {
        "task": "app.tasks.reconcile_pending_payments",
        "schedule": 300.0,
    },
}
