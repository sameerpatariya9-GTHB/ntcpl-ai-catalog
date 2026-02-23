import json
import requests

with open("response.json") as f:
    data = json.load(f)

upload_url = data["upload_url"]

with open("test.zip", "rb") as f:
    r = requests.put(
        upload_url,
        data=f,
        headers={"Content-Type": "application/zip"},
    )

print("Upload status:", r.status_code)
