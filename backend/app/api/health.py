from fastapi import APIRouter
from sqlalchemy import text
from app.database import engine
import redis
import boto3

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check():
    status = {
        "api": "ok",
        "database": "unknown",
        "redis": "unknown",
        "s3": "unknown",
    }

    # -------------------------
    # Check Database
    # -------------------------
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        status["database"] = "ok"
    except Exception:
        status["database"] = "down"

    # -------------------------
    # Check Redis
    # -------------------------
    try:
        r = redis.Redis(host="redis", port=6379)
        r.ping()
        status["redis"] = "ok"
    except Exception:
        status["redis"] = "down"

    # -------------------------
    # Check S3
    # -------------------------
    try:
        s3 = boto3.client("s3", region_name="eu-north-1")
        s3.list_buckets()
        status["s3"] = "ok"
    except Exception:
        status["s3"] = "down"

    overall_status = (
        "healthy"
        if all(v == "ok" for v in status.values())
        else "degraded"
    )

    return {
        "status": overall_status,
        "services": status,
    }
