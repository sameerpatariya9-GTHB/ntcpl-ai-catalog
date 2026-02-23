from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from uuid import UUID
import logging

from app.models.schemas import (
    UploadInitRequest,
    UploadInitResponse,
    UploadCompleteRequest,
    UploadCompleteResponse,
    UploadResultResponse,
)

from app.services.s3_storage import S3Storage
from app.tasks import process_job_task
from app.database import get_db
from app.models.job import Job

# -------------------------------
# Constants
# -------------------------------
MAX_FILE_SIZE = 1024 * 1024 * 1024  # 1GB

# -------------------------------
# Logging Configuration
# -------------------------------
logger = logging.getLogger("uploads")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(name)s - %(message)s",
)

router = APIRouter(prefix="/api/uploads", tags=["uploads"])
storage = S3Storage()


# -------------------------------
# INIT UPLOAD
# -------------------------------
@router.post("/init", response_model=UploadInitResponse)
def init_upload(
    payload: UploadInitRequest,
    db: Session = Depends(get_db),
):
    if not payload.filename:
        raise HTTPException(status_code=400, detail="Filename required")

    if not payload.content_type:
        raise HTTPException(status_code=400, detail="Content type required")

    if payload.file_size > MAX_FILE_SIZE:
        logger.warning(
            f"[INIT] size_exceeded email={payload.email} size={payload.file_size}"
        )
        raise HTTPException(
            status_code=400,
            detail="File size exceeds 1GB limit",
        )

    logger.info(
        f"[INIT] email={payload.email} filename={payload.filename} size={payload.file_size}"
    )

    # Generate presigned upload URL
    job_id, s3_key, upload_url = storage.generate_upload_url(
        filename=payload.filename,
        content_type=payload.content_type,
    )

    logger.info(f"[INIT] job_created job_id={job_id} s3_key={s3_key}")

    # Save job in database
    new_job = Job(
        id=job_id,
        email=payload.email,
        s3_key=s3_key,
        status="pending",
    )

    db.add(new_job)
    db.commit()

    return UploadInitResponse(
        job_id=str(job_id),
        upload_url=upload_url,
        expires_in=900,
    )


# -------------------------------
# COMPLETE UPLOAD
# -------------------------------
@router.post("/complete", response_model=UploadCompleteResponse)
def complete_upload(
    payload: UploadCompleteRequest,
    db: Session = Depends(get_db),
):
    logger.info(f"[COMPLETE] job_id={payload.job_id}")

    job = db.query(Job).filter(Job.id == payload.job_id).first()

    if not job:
        logger.warning(f"[COMPLETE] job_not_found job_id={payload.job_id}")
        raise HTTPException(status_code=404, detail="Job not found")

    if job.status != "pending":
        logger.warning(
            f"[COMPLETE] invalid_state job_id={payload.job_id} status={job.status}"
        )
        raise HTTPException(status_code=400, detail="Invalid job state")

    # Verify file exists in S3
    if not storage.object_exists(job.s3_key):
        logger.error(
            f"[COMPLETE] s3_missing job_id={job.id} key={job.s3_key}"
        )
        job.status = "failed"
        job.error_message = "File not found in S3"
        db.commit()
        raise HTTPException(status_code=400, detail="File not found in S3")

    # Verify actual file size from S3
    actual_size = storage.get_object_size(job.s3_key)

    if actual_size > MAX_FILE_SIZE:
        logger.error(
            f"[COMPLETE] size_exceeded job_id={job.id} size={actual_size}"
        )
        job.status = "failed"
        job.error_message = "File size exceeds 1GB limit"
        db.commit()
        raise HTTPException(
            status_code=400,
            detail="File size exceeds 1GB limit",
        )

    # Mark job as uploaded
    job.status = "uploaded"
    db.commit()

    logger.info(f"[COMPLETE] uploaded job_id={job.id}")

    # Trigger Celery task
    process_job_task.delay(str(job.id))

    return UploadCompleteResponse(
        job_id=str(job.id),
        status=job.status,
        message="Upload confirmed",
    )


# -------------------------------
# STATUS ENDPOINT
# -------------------------------
@router.get("/status/{job_id}")
def get_upload_status(
    job_id: UUID,
    db: Session = Depends(get_db),
):
    logger.info(f"[STATUS] job_id={job_id}")

    job = db.query(Job).filter(Job.id == job_id).first()

    if not job:
        logger.warning(f"[STATUS] job_not_found job_id={job_id}")
        raise HTTPException(status_code=404, detail="Job not found")

    return {
        "job_id": str(job.id),
        "status": job.status,
        "created_at": job.created_at,
        "completed_at": job.completed_at,
        "error_message": job.error_message,
        "result_s3_key": job.result_s3_key,
    }


# -------------------------------
# GET RESULT
# -------------------------------
@router.get("/result/{job_id}", response_model=UploadResultResponse)
def get_result(job_id: str, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()

    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    if job.status != "completed":
        raise HTTPException(
            status_code=400,
            detail=f"Job not completed. Current status: {job.status}",
        )

    if not job.result_s3_key:
        raise HTTPException(
            status_code=500,
            detail="Result file missing",
        )

    result_url = storage.generate_download_url(job.result_s3_key)

    return UploadResultResponse(
        job_id=str(job.id),
        status=job.status,
        result_url=result_url,
    )
