import os
import re
import shutil
import zipfile
import logging
from datetime import datetime
from collections import defaultdict

from openpyxl import Workbook
from PIL import Image
import boto3

from app.models.job import Job
from app.database import SessionLocal

# ---------------- CONFIG ----------------
SUPPORTED_FORMATS = {".jpg", ".jpeg", ".png", ".webp", ".avif", ".tiff", ".bmp"}
BUCKET_NAME = "ntcpl-image-catalog-temp"
REGION = "eu-north-1"

s3 = boto3.client("s3", region_name=REGION)

NUMBER_REGEX = re.compile(r"\s*\((\d+)\)$")

logger = logging.getLogger("processing")


# ---------------- Utility ----------------
def sanitize_name(name: str) -> str:
    name = name.strip().lower()
    name = re.sub(r"[^\w\s-]", "", name)
    name = re.sub(r"\s+", "_", name)
    return name


def collect_images(temp_dir):
    product_map = defaultdict(list)

    for root, _, files in os.walk(temp_dir):
        for file in files:
            ext = os.path.splitext(file)[1].lower()
            if ext not in SUPPORTED_FORMATS:
                continue

            name_without_ext = os.path.splitext(file)[0].strip()
            match = NUMBER_REGEX.search(name_without_ext)

            if match:
                base_name = NUMBER_REGEX.sub("", name_without_ext).strip()
            else:
                base_name = name_without_ext

            sanitized = sanitize_name(base_name)
            full_path = os.path.join(root, file)

            product_map[sanitized].append(full_path)

    return product_map


# ---------------- Main Processing Logic ----------------
def process_job(job_id: str):
    db = SessionLocal()
    temp_dir = f"/tmp/image_catalog/{job_id}"
    os.makedirs(temp_dir, exist_ok=True)

    try:
        job = db.query(Job).filter(Job.id == job_id).first()
        if not job:
            logger.error(f"[PROCESS] job_not_found job_id={job_id}")
            return

        if job.status not in ["uploaded", "processing"]:
            logger.warning(f"[PROCESS] invalid_state job_id={job_id}")
            return

        logger.info(f"[PROCESS] started job_id={job_id}")

        job.status = "processing"
        db.commit()

        # -------- Download ZIP --------
        zip_path = os.path.join(temp_dir, "input.zip")
        s3.download_file(BUCKET_NAME, job.s3_key, zip_path)

        # -------- Extract ZIP --------
        with zipfile.ZipFile(zip_path, "r") as zip_ref:
            zip_ref.extractall(temp_dir)

        # -------- Group Images --------
        grouped_images = collect_images(temp_dir)

        products = {}

        # -------- Process Each Product --------
        for product_key, image_paths in grouped_images.items():

            products[product_key] = {}

            # Sort to keep deterministic order
            image_paths.sort()

            for index, image_path in enumerate(image_paths, start=1):

                if index > 10:
                    break

                output_filename = f"{product_key}_{index}.jpg"
                output_local = os.path.join(temp_dir, output_filename)

                with Image.open(image_path) as img:
                    img = img.convert("RGB")
                    img.save(output_local, format="JPEG", quality=90)

                s3_key = f"storage/uploads/{product_key}/{output_filename}"

                s3.upload_file(
                    output_local,
                    BUCKET_NAME,
                    s3_key,
                    ExtraArgs={
                        "ContentType": "image/jpeg",
                        "ContentDisposition": "inline"
                    }
                )

                public_url = f"https://{BUCKET_NAME}.s3.{REGION}.amazonaws.com/{s3_key}"

                products[product_key][index] = public_url

        # -------- Generate Excel --------
        excel_path = os.path.join(temp_dir, "catalog.xlsx")

        wb = Workbook()
        ws = wb.active
        ws.title = "Image_Catalog"

        headers = ["Image File Name"] + \
                  [f"Public Image URL {i}" for i in range(1, 11)] + \
                  ["Product Description"]

        ws.append(headers)

        for product, images in products.items():
            row = [product]
            for i in range(1, 11):
                row.append(images.get(i, ""))
            row.append("")
            ws.append(row)

        wb.save(excel_path)

        excel_s3_key = f"storage/catalogs/{job_id}/catalog.xlsx"
        s3.upload_file(excel_path, BUCKET_NAME, excel_s3_key)

        # -------- Mark Completed --------
        job.status = "completed"
        job.completed_at = datetime.utcnow()
        job.result_s3_key = excel_s3_key
        job.error_message = None
        db.commit()

        logger.info(f"[PROCESS] completed job_id={job_id}")

    except Exception as e:
        logger.error(f"[PROCESS] failed job_id={job_id} error={str(e)}")

        job = db.query(Job).filter(Job.id == job_id).first()
        if job:
            job.status = "failed"
            job.error_message = str(e)
            job.completed_at = datetime.utcnow()
            db.commit()

    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
        db.close()
