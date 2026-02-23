from pydantic import BaseModel, EmailStr, Field


class UploadInitRequest(BaseModel):
    email: EmailStr
    filename: str = Field(..., min_length=1)
    content_type: str = Field(..., min_length=1)
    file_size: int = Field(..., gt=0)


class UploadInitResponse(BaseModel):
    job_id: str
    upload_url: str
    expires_in: int


class UploadCompleteRequest(BaseModel):
    job_id: str = Field(..., min_length=1)


class UploadCompleteResponse(BaseModel):
    job_id: str
    status: str
    message: str

class UploadResultResponse(BaseModel):
    job_id: str
    status: str
    result_url: str

