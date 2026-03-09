import base64
from pathlib import Path
from typing import Any, Optional

import ddddocr
from fastapi import FastAPI, File, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from PIL import Image

from ocr_service import OCRService

BACKEND_PORT = 8000
FRONTEND_PORT = 5173
# 兼容 Pillow 10+：Image.ANTIALIAS 被移除，回退到 LANCZOS
if not hasattr(Image, "ANTIALIAS"):
    Image.ANTIALIAS = Image.Resampling.LANCZOS

app = FastAPI(title="OCR API", version="1.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        f"http://localhost:{BACKEND_PORT}",
        f"http://127.0.0.1:{BACKEND_PORT}",
        f"http://210.36.22.245:8765"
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
FRONTEND_DIST_DIR = BASE_DIR / "ocr-fronted" / "dist"
rapid_ocr = OCRService(model_dir=MODEL_DIR, model_version=MODEL_VERSION)

if FRONTEND_DIST_DIR.exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST_DIR / "assets"), name="frontend_assets")


class ApiResponse(BaseModel):
    sucess: bool
    message: str
    data: dict[str, Any]


class Base64ImageRequest(BaseModel):
    image_base64: Optional[str] = None


def success_response(data: Optional[dict[str, Any]] = None, message: str = "") -> ApiResponse:
    return ApiResponse(sucess=True, message=message, data=data or {})


def error_response(message: str, data: Optional[dict[str, Any]] = None) -> ApiResponse:
    return ApiResponse(sucess=False, message=message, data=data or {})

@app.get("/")
def frontend_index():
    index_file = FRONTEND_DIST_DIR / "index.html"
    if index_file.exists():
        return FileResponse(index_file)

    return JSONResponse(
        status_code=503,
        content={
            "sucess": False,
            "message": "前端未构建，请先在 ocr-fronted 目录执行 npm run build",
            "data": {},
        },
    )

@app.get("/health", response_model=ApiResponse)
def health_check() -> ApiResponse:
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

    return success_response(
        data={
            "status": "ok",
            "rapid_ocr": {
                "available": rapid_available,
                "model_dir": str(MODEL_DIR),
                "model_version": MODEL_VERSION,
                "message": rapid_message,
            },
        },
        message="健康检查完成",
    )


@app.post("/ocr/classify", response_model=ApiResponse)
async def classify_captcha(file: UploadFile | None = File(None)) -> ApiResponse:
    if not file or not file.filename:
        return error_response("未上传文件")

    try:
        img_bytes = await file.read()
        if not img_bytes:
            return error_response("文件内容为空")

        result = ocr.classification(img_bytes)
        return success_response(data={"text": result}, message="识别成功")
    except Exception as e:
        return error_response(f"识别失败: {str(e)}")


@app.post("/ocr/classify_base64", response_model=ApiResponse)
def classify_captcha_base64(payload: Base64ImageRequest) -> ApiResponse:
    try:
        image_base64 = (payload.image_base64 or "").strip()
        if not image_base64:
            return error_response("image_base64 不能为空")

        # 兼容 data URL: data:image/png;base64,xxxx
        if "," in image_base64 and image_base64.startswith("data:"):
            image_base64 = image_base64.split(",", 1)[1]

        img_bytes = base64.b64decode(image_base64, validate=True)
        if not img_bytes:
            return error_response("解码后图片为空")

        result = ocr.classification(img_bytes)
        return success_response(data={"text": result}, message="识别成功")
    except Exception as e:
        return error_response(f"base64 图片解析或识别失败: {str(e)}")


@app.post("/ocr/recognize", response_model=ApiResponse)
async def recognize_text(file: UploadFile | None = File(None)) -> ApiResponse:
    """通用 OCR 文本识别接口（RapidOCR）"""
    if not file or not file.filename:
        return error_response("未上传文件")

    if not MODEL_DIR.exists():
        return error_response(f"模型目录不存在: {MODEL_DIR}")

    try:
        img_bytes = await file.read()
        if not img_bytes:
            return error_response("文件内容为空")

        result = rapid_ocr.recognize_image_bytes(img_bytes)
        inner_success = bool(result.get("success"))
        inner_message = str(result.get("message", ""))
        inner_data = result.get("data") if isinstance(result.get("data"), dict) else {}

        if inner_success:
            return success_response(data=inner_data, message=inner_message or "识别成功")

        return error_response(inner_message or "识别失败", data=inner_data)
    except Exception as e:
        return error_response(f"识别失败: {str(e)}")


@app.post("/ocr/recognize_base64", response_model=ApiResponse)
def recognize_text_base64(payload: Base64ImageRequest) -> ApiResponse:
    """通用 OCR base64 识别接口（RapidOCR）"""
    if not MODEL_DIR.exists():
        return error_response(f"模型目录不存在: {MODEL_DIR}")

    try:
        image_base64 = (payload.image_base64 or "").strip()
        if not image_base64:
            return error_response("image_base64 不能为空")

        if "," in image_base64 and image_base64.startswith("data:"):
            image_base64 = image_base64.split(",", 1)[1]

        img_bytes = base64.b64decode(image_base64, validate=True)
        if not img_bytes:
            return error_response("解码后图片为空")

        result = rapid_ocr.recognize_image_bytes(img_bytes)
        inner_success = bool(result.get("success"))
        inner_message = str(result.get("message", ""))
        inner_data = result.get("data") if isinstance(result.get("data"), dict) else {}

        if inner_success:
            return success_response(data=inner_data, message=inner_message or "识别成功")

        return error_response(inner_message or "识别失败", data=inner_data)
    except Exception as e:
        return error_response(f"base64 图片解析或识别失败: {str(e)}")


if __name__ == "__main__":
    import uvicorn
    print(f"\n===================== WebUI: http://localhost:{BACKEND_PORT} ======================================\n")
    uvicorn.run("main:app", host="0.0.0.0", port=BACKEND_PORT, reload=True)
