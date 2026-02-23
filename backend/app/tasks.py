from app.celery_app import celery_app
from app.services.processing_service import process_job


@celery_app.task(bind=True, max_retries=3)
def process_job_task(self, job_id: str):
    try:
        process_job(job_id)
    except Exception as exc:
        raise self.retry(exc=exc, countdown=10)
