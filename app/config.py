"""Application settings, read from environment variables (see .env.example)."""
from functools import lru_cache
import os


class Settings:
    def __init__(self) -> None:
        self.mongo_url: str = os.getenv("MONGO_URL", "mongodb://localhost:27017")
        self.mongo_db: str = os.getenv("MONGO_DB", "visionpay")
        # "easyocr" in production; "none" disables OCR (useful for UI work without a GPU/CPU model download)
        self.ocr_engine: str = os.getenv("OCR_ENGINE", "easyocr")
        self.ocr_gpu: bool = os.getenv("OCR_GPU", "false").lower() == "true"
        self.max_image_side: int = int(os.getenv("MAX_IMAGE_SIDE", "1280"))
        self.max_upload_mb: int = int(os.getenv("MAX_UPLOAD_MB", "8"))


@lru_cache
def get_settings() -> Settings:
    return Settings()
