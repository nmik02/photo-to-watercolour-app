import cv2
import numpy as np

from fastapi import FastAPI, HTTPException, Response, UploadFile
from fastapi.concurrency import run_in_threadpool

from watercolour import watercolour as apply_watercolour

app = FastAPI()

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
ALLOWED_TYPES = {"image/png", "image/jpeg"}

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
JPEG_SIGNATURE = b"\xff\xd8\xff"

@app.post("/watercolour")
async def watercolour_route(file: UploadFile):
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(status_code=400, detail="File must be PNG or JPEG")

    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Image exceeds 10 MB")

    if not (data.startswith(PNG_SIGNATURE) or data.startswith(JPEG_SIGNATURE)):
        raise HTTPException(status_code=400, detail="Invalid PNG or JPEG")

    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise HTTPException(status_code=400, detail="Could not read image")

    height, width = img.shape[:2]
    if width > 8000 or height > 8000 or width * height > 40_000_000:
        raise HTTPException(status_code=400, detail="Image dimensions are too large")

    result = await run_in_threadpool(apply_watercolour, img)

    ok, png = cv2.imencode(".png", result)
    if not ok:
        raise HTTPException(status_code=500, detail="Could not encode image")

    return Response(content=png.tobytes(), media_type="image/png")