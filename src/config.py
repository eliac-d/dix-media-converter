import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    MAX_BYTES: int = int(os.environ.get("MAX_BYTES", 50 * 1048576))
    MAX_DURATION: int = int(os.environ.get("MAX_DURATION", 25))
    FFMPEG_TIMEOUT: int = int(os.environ.get("FFMPEG_TIMEOUT", 60))
    CONCURRENCY: int = int(os.environ.get("CONCURRENCY", 4))
    STICKER_SIZE: int = int(os.environ.get("STICKER_SIZE", 512))
    STICKER_FPS: int = int(os.environ.get("STICKER_FPS", 10))
    STICKER_QUALITY: int = int(os.environ.get("STICKER_QUALITY", 80))
    STICKER_MAX_KB: int = int(os.environ.get("STICKER_MAX_KB", 800))


settings = Settings()