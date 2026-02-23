import uuid
from sqlalchemy import Column, String, Text, TIMESTAMP
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func
from app.database import Base


class Job(Base):
    __tablename__ = "jobs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(Text, nullable=False)
    s3_key = Column(Text, nullable=False)
    status = Column(String, nullable=False, default="pending")
    created_at = Column(TIMESTAMP, server_default=func.now(), nullable=False)

    # NEW FIELDS
    completed_at = Column(TIMESTAMP, nullable=True)
    error_message = Column(Text, nullable=True)
    result_s3_key = Column(Text, nullable=True)
