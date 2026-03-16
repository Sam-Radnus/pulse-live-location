from celery import Celery

from config import REDIS_BROKER_URL

app = Celery(
    "pulse",
    broker=REDIS_BROKER_URL,
    include=["celery_worker.tasks"],
)

app.conf.beat_schedule = {
    "flush-to-postgres": {
        "task": "celery_worker.tasks.flush_redis_to_postgres",
        "schedule": 5.0,
    },
}
