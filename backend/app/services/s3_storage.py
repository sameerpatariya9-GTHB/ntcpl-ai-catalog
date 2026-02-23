import uuid
import boto3
from botocore.exceptions import ClientError


class S3Storage:
    def __init__(self):
        self.bucket_name = "ntcpl-image-catalog-temp"
        self.region = "eu-north-1"

        self.s3 = boto3.client(
            "s3",
            region_name=self.region,
        )

    # --------------------------------------------------
    # Generate Presigned Upload URL (PUT)
    # --------------------------------------------------
    def generate_upload_url(self, filename: str, content_type: str):
        job_id = str(uuid.uuid4())
        s3_key = f"raw/{job_id}/{filename}"

        upload_url = self.s3.generate_presigned_url(
            ClientMethod="put_object",
            Params={
                "Bucket": self.bucket_name,
                "Key": s3_key,
                "ContentType": content_type,
            },
            ExpiresIn=900,
        )

        return job_id, s3_key, upload_url

    # --------------------------------------------------
    # Generate Presigned Download URL (GET)
    # --------------------------------------------------
    def generate_download_url(self, key: str, expires_in: int = 900) -> str:
        return self.s3.generate_presigned_url(
            ClientMethod="get_object",
            Params={
                "Bucket": self.bucket_name,
                "Key": key,
            },
            ExpiresIn=expires_in,
        )

    # --------------------------------------------------
    # Check If Object Exists
    # --------------------------------------------------
    def object_exists(self, key: str) -> bool:
        try:
            self.s3.head_object(Bucket=self.bucket_name, Key=key)
            return True
        except ClientError:
            return False

    # --------------------------------------------------
    # Get Object Size
    # --------------------------------------------------
    def get_object_size(self, key: str) -> int:
        response = self.s3.head_object(
            Bucket=self.bucket_name,
            Key=key,
        )
        return response["ContentLength"]
