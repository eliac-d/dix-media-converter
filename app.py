import asyncio
import logging
import os
import shutil
import tempfile
from dataclasses import dataclass

import os; os.environ["GRADIO_SSR_MODE"] = "False"
import spaces
import gradio as gr
import imageio_ffmpeg
import uvicorn
from fastapi import FastAPI, File, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response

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
logger = logging.getLogger("dix-media-converter")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")

_semaphore: asyncio.Semaphore | None = None


class ConversionError(Exception):
    pass


class InvalidInputError(Exception):
    pass


def _get_ffmpeg_bin() -> str:
    env = os.environ.get("IMAGEIO_FFMPEG_EXE")
    if env and os.path.isfile(env):
        return env
    system = shutil.which("ffmpeg")
    if system:
        return system
    try:
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def _get_semaphore() -> asyncio.Semaphore:
    global _semaphore
    if _semaphore is None:
        _semaphore = asyncio.Semaphore(settings.CONCURRENCY)
    return _semaphore


async def run_ffmpeg(data: bytes, in_ext: str, out_ext: str, args: list[str], timeout: int | None = None) -> bytes:
    timeout = timeout or settings.FFMPEG_TIMEOUT
    ffmpeg_bin = _get_ffmpeg_bin()

    async with _get_semaphore():
        with tempfile.TemporaryDirectory(prefix="dix_") as tmp:
            inp = os.path.join(tmp, f"in{in_ext}")
            out = os.path.join(tmp, f"out{out_ext}")
            with open(inp, "wb") as f:
                f.write(data)

            cmd = [
                ffmpeg_bin, "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
                "-threads", "2", "-i", inp, *args, out,
            ]

            try:
                proc = await asyncio.create_subprocess_exec(
                    *cmd,
                    stdout=asyncio.subprocess.DEVNULL,
                    stderr=asyncio.subprocess.PIPE,
                )
            except FileNotFoundError:
                raise ConversionError("ffmpeg no está instalado en el servidor")

            try:
                _, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
            except asyncio.TimeoutError:
                try:
                    proc.kill()
                except ProcessLookupError:
                    pass
                await proc.wait()
                raise ConversionError(f"ffmpeg excedió el tiempo límite ({timeout}s)")

            if proc.returncode != 0:
                err = stderr.decode("utf-8", "ignore").strip() or "ffmpeg falló sin salida"
                raise ConversionError(err[:500])

            if not os.path.exists(out):
                raise ConversionError("ffmpeg no generó el archivo de salida")

            with open(out, "rb") as f:
                return f.read()


def detect_format(data: bytes) -> str:
    if len(data) < 12:
        return "unknown"
    if data[:4] == b"\x89PNG":
        return "png"
    if data[:2] == b"\xff\xd8":
        return "jpeg"
    if data[:4] == b"GIF8":
        return "gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    if data[4:8] == b"ftyp":
        brand = data[8:12]
        if brand == b"M4A ":
            return "m4a"
        if brand == b"qt  ":
            return "mov"
        if brand in (b"heic", b"heix", b"mif1"):
            return "heic"
        return "mp4"
    if data[:4] == b"OggS":
        return "ogg"
    if data[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"):
        return "mp3"
    if data[:4] == b"fLaC":
        return "flac"
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return "wav"
    return "unknown"


async def video_to_mp3(data: bytes) -> bytes:
    return await run_ffmpeg(data, ".mp4", ".mp3", [
        "-vn", "-c:a", "libmp3lame", "-b:a", "128k", "-ar", "44100", "-ac", "2",
    ])


async def video_to_webp(data: bytes) -> bytes:
    max_bytes = settings.STICKER_MAX_KB * 1024
    size = settings.STICKER_SIZE
    max_dur = settings.MAX_DURATION

    profiles = [
        (settings.STICKER_FPS, settings.STICKER_QUALITY),
        (8, 60), (6, 45), (5, 30), (4, 20),
    ]

    last_result = None
    last_error = None

    for fps, q in profiles:
        try:
            result = await run_ffmpeg(data, ".mp4", ".webp", [
                "-t", str(max_dur),
                "-vf", (
                    f"fps={fps},"
                    f"scale={size}:{size}:force_original_aspect_ratio=decrease:flags=lanczos,"
                    f"format=yuva420p,"
                    f"pad={size}:{size}:-1:-1:color=#00000000"
                ),
                "-c:v", "libwebp_anim", "-lossless", "0", "-compression_level", "6",
                "-q:v", str(q), "-loop", "0", "-preset", "picture", "-an",
                "-fps_mode", "passthrough",
            ])
            last_result = result
            if len(result) <= max_bytes:
                return result
        except ConversionError as e:
            last_error = e

    if last_result is not None:
        return last_result
    raise ConversionError(f"No se pudo generar un WebP válido: {last_error}")


async def audio_to_ogg(data: bytes) -> bytes:
    return await run_ffmpeg(data, ".audio", ".ogg", [
        "-vn", "-map", "0:a:0", "-t", str(settings.MAX_DURATION),
        "-af", "aresample=48000:async=1:first_pts=0",
        "-c:a", "libopus", "-b:a", "48k", "-vbr", "on", "-compression_level", "10",
        "-ac", "1", "-ar", "48000", "-application", "audio",
        "-avoid_negative_ts", "make_zero", "-f", "ogg",
    ])


async def audio_to_mp3(data: bytes) -> bytes:
    return await run_ffmpeg(data, ".audio", ".mp3", [
        "-vn", "-c:a", "libmp3lame", "-b:a", "128k", "-ar", "44100",
    ])


_EXT_MAP = {"png": ".png", "jpeg": ".jpg", "gif": ".gif", "webp": ".webp", "heic": ".heic"}


async def image_to_webp(data: bytes, size: int = 512, quality: int = 80) -> bytes:
    fmt = detect_format(data)
    if fmt not in _EXT_MAP:
        raise ConversionError(f"Formato de imagen no soportado: {fmt}")
    vf = (
        f"scale={size}:{size}:force_original_aspect_ratio=decrease:flags=lanczos,"
        f"format=rgba,"
        f"pad={size}:{size}:(ow-iw)/2:(oh-ih)/2:color=#00000000"
    )
    return await run_ffmpeg(data, _EXT_MAP[fmt], ".webp", [
        "-vf", vf, "-c:v", "libwebp", "-lossless", "0", "-q:v", str(quality), "-an",
    ])


api = FastAPI(
    title="Dix Media Converter",
    description="API REST de conversión multimedia para Kiriti-Bot-MD",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)
api.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@api.exception_handler(ConversionError)
async def _conversion_handler(request, exc):
    return JSONResponse(status_code=400, content={"error": str(exc), "type": "conversion"})


@api.exception_handler(InvalidInputError)
async def _invalid_handler(request, exc):
    return JSONResponse(status_code=422, content={"error": str(exc), "type": "invalid_input"})


async def _read_and_check(file: UploadFile) -> bytes:
    data = await file.read()
    if not data:
        raise InvalidInputError("Archivo vacío")
    if len(data) > settings.MAX_BYTES:
        raise InvalidInputError(f"Archivo demasiado grande (máx {settings.MAX_BYTES // 1048576}MB)")
    return data


@api.get("/", tags=["meta"])
async def root():
    return {
        "service": "Dix Media Converter",
        "version": "1.0.0",
        "status": "ok",
        "docs": "/docs",
        "ui": "/ui",
        "endpoints": [
            "/video-to-mp3", "/video-to-webp", "/image-to-webp",
            "/audio-to-ogg", "/audio-to-mp3",
        ],
    }


@api.get("/health", tags=["meta"])
async def health():
    return {"ok": True}


@api.post("/video-to-mp3", tags=["video"])
async def ep_video_to_mp3(file: UploadFile = File(...)):
    return Response(content=await video_to_mp3(await _read_and_check(file)), media_type="audio/mpeg")


@api.post("/video-to-webp", tags=["video"])
async def ep_video_to_webp(file: UploadFile = File(...)):
    return Response(content=await video_to_webp(await _read_and_check(file)), media_type="image/webp")


@api.post("/image-to-webp", tags=["image"])
async def ep_image_to_webp(
    file: UploadFile = File(...),
    size: int = Query(default=512, ge=32, le=1024),
    quality: int = Query(default=80, ge=10, le=100),
):
    return Response(
        content=await image_to_webp(await _read_and_check(file), size=size, quality=quality),
        media_type="image/webp",
    )


@api.post("/audio-to-ogg", tags=["audio"])
async def ep_audio_to_ogg(file: UploadFile = File(...)):
    return Response(content=await audio_to_ogg(await _read_and_check(file)), media_type="audio/ogg")


@api.post("/audio-to-mp3", tags=["audio"])
async def ep_audio_to_mp3(file: UploadFile = File(...)):
    return Response(content=await audio_to_mp3(await _read_and_check(file)), media_type="audio/mpeg")


with gr.Blocks(title="Dix Media Converter") as demo:
    gr.Markdown(
        "# 🎬 Dix Media Converter\n\n"
        "API REST de conversión multimedia para **Kiriti-Bot-MD**.\n\n"
        "## Endpoints\n\n"
        "- `POST /video-to-mp3` — Video → MP3\n"
        "- `POST /video-to-webp` — Video → WebP animado\n"
        "- `POST /image-to-webp` — Imagen → WebP sticker\n"
        "- `POST /audio-to-ogg` — Audio → Ogg Opus\n"
        "- `POST /audio-to-mp3` — Audio → MP3\n\n"
        "📖 Docs: [`/docs`](/api/docs)\n"
    )


@spaces.GPU
def gpu_check():
    return "ok"


with demo:
    gr.Button("GPU").click(gpu_check, outputs=gr.Textbox())

import io
from urllib.parse import urlparse
import httpx

HOSTS = {"cdn.dixhub.one", "cdn.dix.lat"}

@api.get("/video-to-mp3", tags=["audio"])
async def ep_video_url_to_mp3(url: str):
    u = urlparse(url)
    if u.scheme != "https" or u.hostname not in HOSTS:
        return JSONResponse({"error": "URL no permitida"}, 400)
    data = bytearray()
    async with httpx.AsyncClient(timeout=60) as client:
        async with client.stream("GET", url) as r:
            if r.status_code != 200:
                return JSONResponse({"error": "No se pudo descargar"}, 400)
            async for chunk in r.aiter_bytes():
                data += chunk
                if len(data) > 52428800:
                    return JSONResponse({"error": "Máximo 50MB"}, 413)
    post = next(x.endpoint for x in api.routes if getattr(x, "path", "") == "/video-to-mp3" and "POST" in x.methods)
    return await post(file=UploadFile(file=io.BytesIO(data), filename="video.mp4"))


demo.launch(prevent_thread_lock=True)

from starlette.routing import Mount
demo.app.router.routes.insert(0, Mount("/api", app=api))
demo.block_thread()
