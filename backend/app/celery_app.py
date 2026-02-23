from celery import Celery

celery_app = Celery(
    "image_catalog",
    broker="redis://redis:6379/0",
    backend="redis://redis:6379/0",
)

# This is the important part
celery_app.autodiscover_tasks(["app"])

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
)
