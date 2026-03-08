import base64
from pathlib import Path

import ddddocr
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from PIL import Image

from ocr_service import OCRService

# 兼容 Pillow 10+：Image.ANTIALIAS 被移除，回退到 LANCZOS
if not hasattr(Image, "ANTIALIAS"):
    Image.ANTIALIAS = Image.Resampling.LANCZOS

app = FastAPI(title="OCR API", version="1.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==================== 原验证码 OCR（ddddocr） ====================
ocr = ddddocr.DdddOcr()

# ==================== 新通用 OCR（RapidOCR） ====================
BASE_DIR = Path(__file__).resolve().parent
MODEL_DIR = BASE_DIR / "models"
MODEL_VERSION = "v5"
rapid_ocr = OCRService(model_dir=MODEL_DIR, model_version=MODEL_VERSION)


@app.get("/health")
def health_check() -> dict:
    rapid_available = True
    rapid_message = "ok"

    if not MODEL_DIR.exists():
        rapid_available = False
        rapid_message = f"模型目录不存在: {MODEL_DIR}"
    else:
        try:
            rapid_ocr.preheat()
        except Exception as e:
            rapid_available = False
            rapid_message = str(e)

    return {
        "status": "ok",
        "rapid_ocr": {
            "available": rapid_available,
            "model_dir": str(MODEL_DIR),
            "model_version": MODEL_VERSION,
            "message": rapid_message,
        },
    }


@app.post("/ocr/classify")
async def classify_captcha(file: UploadFile = File(...)) -> dict:
    if not file.filename:
        raise HTTPException(status_code=400, detail="未上传文件")

    try:
        img_bytes = await file.read()
        if not img_bytes:
            raise HTTPException(status_code=400, detail="文件内容为空")

        result = ocr.classification(img_bytes)
        return {"code": 0, "result": result}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"识别失败: {str(e)}")


class Base64ImageRequest(BaseModel):
    image_base64: str


@app.post("/ocr/classify_base64")
def classify_captcha_base64(payload: Base64ImageRequest) -> dict:
    try:
        image_base64 = payload.image_base64.strip()
        if not image_base64:
            raise HTTPException(status_code=400, detail="image_base64 不能为空")

        # 兼容 data URL: data:image/png;base64,xxxx
        if "," in image_base64 and image_base64.startswith("data:"):
            image_base64 = image_base64.split(",", 1)[1]

        img_bytes = base64.b64decode(image_base64, validate=True)
        if not img_bytes:
            raise HTTPException(status_code=400, detail="解码后图片为空")

        result = ocr.classification(img_bytes)
        return {"code": 0, "result": result}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"base64 图片解析或识别失败: {str(e)}")


@app.post("/ocr/recognize")
async def recognize_text(file: UploadFile = File(...)) -> dict:
    """通用 OCR 文本识别接口（RapidOCR）"""
    if not file.filename:
        raise HTTPException(status_code=400, detail="未上传文件")

    if not MODEL_DIR.exists():
        raise HTTPException(status_code=500, detail=f"模型目录不存在: {MODEL_DIR}")

    try:
        img_bytes = await file.read()
        if not img_bytes:
            raise HTTPException(status_code=400, detail="文件内容为空")

        result = rapid_ocr.recognize_image_bytes(img_bytes)
        if result.get("success"):
            return result

        raise HTTPException(status_code=400, detail=result.get("message", "识别失败"))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"识别失败: {str(e)}")


@app.post("/ocr/recognize_base64")
def recognize_text_base64(payload: Base64ImageRequest) -> dict:
    """通用 OCR base64 识别接口（RapidOCR）"""
    if not MODEL_DIR.exists():
        raise HTTPException(status_code=500, detail=f"模型目录不存在: {MODEL_DIR}")

    try:
        image_base64 = payload.image_base64.strip()
        if not image_base64:
            raise HTTPException(status_code=400, detail="image_base64 不能为空")

        if "," in image_base64 and image_base64.startswith("data:"):
            image_base64 = image_base64.split(",", 1)[1]

        img_bytes = base64.b64decode(image_base64, validate=True)
        if not img_bytes:
            raise HTTPException(status_code=400, detail="解码后图片为空")

        result = rapid_ocr.recognize_image_bytes(img_bytes)
        if result.get("success"):
            return result

        raise HTTPException(status_code=400, detail=result.get("message", "识别失败"))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"base64 图片解析或识别失败: {str(e)}")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
