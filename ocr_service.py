# -*- coding: utf-8 -*-
"""
OCR 核心服务模块（RapidOCR + ONNX Runtime）
可在独立项目中直接 import 使用，不依赖 Flask。
"""

import os
import time
from pathlib import Path
from typing import Any, Dict, Optional, Union


class OCRService:
    """可复用的 OCR 服务类（RapidOCR + ONNX Runtime）"""

    def __init__(self, model_dir: Union[str, Path], model_version: str = "v4"):
        self.model_dir = Path(model_dir).resolve()
        self.model_version = (model_version or "v4").lower()
        self._engine = None

        try:
            from rapidocr_onnxruntime import RapidOCR  # noqa: F401
            self._ocr_available = True
        except ImportError:
            self._ocr_available = False

    @staticmethod
    def _get_model_config(model_version: str) -> Dict[str, Any]:
        if model_version == "v4":
            return {
                "det_limit_side_len": 2400,
                "rec_batch_num": 64,
                "det_box_thresh": 0.68,
                "det_db_unclip_ratio": 1.5,
                "det_db_thresh": 0.38,
                "det_db_box_thresh": 0.68,
            }

        if model_version == "v5":
            cpu_cores = os.cpu_count() or 4
            if cpu_cores <= 4:
                rec_batch_num, det_limit_side_len = 4, 1800
            elif cpu_cores <= 8:
                rec_batch_num, det_limit_side_len = 6, 2000
            elif cpu_cores <= 16:
                rec_batch_num, det_limit_side_len = 8, 2400
            else:
                rec_batch_num, det_limit_side_len = 12, 3000

            return {
                "det_limit_side_len": det_limit_side_len,
                "rec_batch_num": rec_batch_num,
                "det_box_thresh": 0.55,
                "det_db_unclip_ratio": 1.7,
                "det_db_thresh": 0.35,
                "det_db_box_thresh": 0.50,
            }

        return OCRService._get_model_config("v4")

    def _build_engine(self):
        if not self._ocr_available:
            raise ImportError("RapidOCR 未安装，请先安装 requirements.txt 中的依赖")

        if not self.model_dir.is_dir():
            raise FileNotFoundError("模型目录不存在: {}".format(self.model_dir))

        from rapidocr_onnxruntime import RapidOCR

        model_config = self._get_model_config(self.model_version)

        params: Dict[str, Any] = {
            "cls_model_path": None,
            "det_limit_type": "max",
            "use_angle_cls": False,
            **model_config,
        }

        if self.model_version == "v5":
            det_file = "ch_PP-OCRv5_det_infer.onnx"
            rec_file = "ch_PP-OCRv5_rec_infer.onnx"
        else:
            det_file = "ch_PP-OCRv4_det_infer.onnx"
            rec_file = "ch_PP-OCRv4_rec_infer.onnx"

        det_path = self.model_dir / det_file
        rec_path = self.model_dir / rec_file
        keys_path = self.model_dir / "ppocr_keys_v1.txt"

        if not (det_path.exists() and rec_path.exists()):
            raise FileNotFoundError("模型文件缺失，请检查: {} 和 {}".format(det_path, rec_path))

        params["det_model_path"] = str(det_path)
        params["rec_model_path"] = str(rec_path)

        if self.model_version == "v4" and keys_path.exists():
            params["rec_keys_path"] = str(keys_path)

        return RapidOCR(**params)

    def get_engine(self):
        if self._engine is None:
            self._engine = self._build_engine()
        return self._engine

    def preheat(self) -> Dict[str, Any]:
        start = time.time()
        self.get_engine()
        return {"success": True, "message": "预热完成", "time": round(time.time() - start, 3)}

    def recognize_image_bytes(self, image_bytes: bytes) -> Dict[str, Any]:
        if not image_bytes:
            return {"success": False, "message": "图片内容为空", "data": None}

        start_time = time.time()

        try:
            engine = self.get_engine()
            result, elapse = engine(image_bytes, use_cls=False)
            total_time: Optional[float] = sum(elapse) if isinstance(elapse, list) else elapse

            if result is None:
                return {
                    "success": False,
                    "message": "未识别到文字",
                    "data": {"text": "", "details": [], "time": round(total_time or 0, 3)},
                }

            full_text = "\n".join([item[1] for item in result])
            details = [
                {"text": item[1], "confidence": round(item[2], 4), "position": item[0]}
                for item in result
            ]

            return {
                "success": True,
                "message": "识别成功",
                "data": {
                    "text": full_text,
                    "details": details,
                    "time": round(total_time, 3) if total_time else round(time.time() - start_time, 3),
                },
            }
        except Exception as e:
            return {"success": False, "message": "识别失败: {}".format(str(e)), "data": None}
