import asyncio
import io
import os
import tempfile
from urllib.parse import urlparse

os.environ["GRADIO_SSR_MODE"] = "False"

try:
    import spaces
except ImportError:
    spaces = None

import gradio as gr
import httpx
import imageio_ffmpeg
from fastapi import FastAPI, File, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from PIL import Image
from starlette.routing import Mount

MAX_BYTES = int(os.environ.get("MAX_BYTES", 50 * 1048576))
MAX_STICKER_SECONDS = int(os.environ.get("MAX_DURATION", 10))
MAX_AUDIO_SECONDS = int(os.environ.get("MAX_AUDIO_DURATION", 600))
TIMEOUT = int(os.environ.get("FFMPEG_TIMEOUT", 120))
STICKER_MAX = int(os.environ.get("STICKER_MAX_KB", 800)) * 1024
HOSTS = set(os.environ.get("ALLOWED_HOSTS", "cdn.dixhub.one,cdn.dix.lat").split(","))
LIMIT = asyncio.Semaphore(int(os.environ.get("CONCURRENCY", 4)))


class ApiError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


async def ffmpeg(data, ext, args, input_args=()):
    with tempfile.TemporaryDirectory() as tmp:
        source = os.path.join(tmp, "in")
        target = os.path.join(tmp, "out" + ext)
        if data is not None:
            with open(source, "wb") as f:
                f.write(data)
        inputs = list(input_args) or ["-i", source]
        process = await asyncio.create_subprocess_exec(
            imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
            "-protocol_whitelist", "file,pipe", *inputs, *args, target,
            stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE,
        )
        try:
            _, error = await asyncio.wait_for(process.communicate(), TIMEOUT)
        except asyncio.TimeoutError:
            process.kill()
            await process.wait()
            raise ApiError("La conversión excedió el tiempo límite", 504)
        if process.returncode != 0 or not os.path.exists(target) or not os.path.getsize(target):
            raise ApiError(error.decode(errors="ignore")[-300:] or "No se pudo convertir")
        with open(target, "rb") as f:
            return f.read()


def square(size):
    return (
        f"scale={size}:{size}:force_original_aspect_ratio=decrease:flags=lanczos,"
        f"format=rgba,pad={size}:{size}:(ow-iw)/2:(oh-ih)/2:color=#00000000"
    )


async def video_to_mp3(data):
    return await ffmpeg(data, ".mp3", ["-vn", "-c:a", "libmp3lame", "-b:a", "128k", "-ar", "44100"])


async def audio_to_ogg(data):
    return await ffmpeg(data, ".ogg", [
        "-vn", "-map", "0:a:0", "-t", str(MAX_AUDIO_SECONDS), "-c:a", "libopus",
        "-b:a", "48k", "-ac", "1", "-ar", "48000", "-avoid_negative_ts", "make_zero",
    ])


async def video_to_webp(data):
    for fps, quality in ((15, 70), (10, 55), (8, 40), (6, 30), (5, 15)):
        result = await ffmpeg(data, ".webp", [
            "-t", str(MAX_STICKER_SECONDS), "-vf", f"fps={fps},{square(512)}",
            "-c:v", "libwebp_anim", "-q:v", str(quality), "-loop", "0", "-an",
        ])
        if len(result) <= STICKER_MAX:
            return result
    raise ApiError("El sticker supera el tamaño máximo, usa un video más corto", 413)


async def image_to_webp(data, size=512, quality=80):
    return await ffmpeg(data, ".webp", [
        "-vf", square(size), "-frames:v", "1", "-c:v", "libwebp", "-q:v", str(quality),
    ])


async def video_to_image(data):
    return await ffmpeg(data, ".jpg", ["-frames:v", "1", "-q:v", "2"])


async def video_to_mp4(data):
    return await ffmpeg(data, ".mp4", [
        "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2", "-c:v", "libx264", "-preset", "veryfast",
        "-crf", "26", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
    ])


def open_image(data):
    try:
        image = Image.open(io.BytesIO(data))
        image.load()
    except Exception:
        raise ApiError("Imagen no válida")
    return image


def first_frame(data):
    output = io.BytesIO()
    open_image(data).convert("RGBA").save(output, "PNG")
    return output.getvalue()


async def webp_to_image(data):
    return await asyncio.to_thread(first_frame, data)


def write_frames(data, folder):
    image = open_image(data)
    lines = []
    total = 0
    path = ""
    for index in range(min(getattr(image, "n_frames", 1), 300)):
        image.seek(index)
        image.load()
        frame = image.convert("RGBA")
        canvas = Image.new("RGBA", frame.size, "white")
        canvas.alpha_composite(frame)
        path = os.path.join(folder, f"{index:04}.png")
        canvas.convert("RGB").save(path)
        duration = (image.info.get("duration") or 100) / 1000
        lines += [f"file '{path}'", f"duration {duration}"]
        total += duration
    if total < 1:
        lines += [f"file '{path}'", f"duration {1 - total}"]
    lines.append(f"file '{path}'")
    listing = os.path.join(folder, "list.txt")
    with open(listing, "w") as f:
        f.write("\n".join(lines))
    return listing


async def webp_to_mp4(data):
    with tempfile.TemporaryDirectory() as folder:
        listing = await asyncio.to_thread(write_frames, data, folder)
        return await ffmpeg(None, ".mp4", [
            "-vf", "fps=20,scale=trunc(iw/2)*2:trunc(ih/2)*2", "-c:v", "libx264",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        ], ["-f", "concat", "-safe", "0", "-i", listing])


OPERATIONS = {
    "video-to-mp3": (video_to_mp3, "audio/mpeg"),
    "audio-to-mp3": (video_to_mp3, "audio/mpeg"),
    "audio-to-ogg": (audio_to_ogg, "audio/ogg"),
    "video-to-webp": (video_to_webp, "image/webp"),
    "image-to-webp": (image_to_webp, "image/webp"),
    "video-to-image": (video_to_image, "image/jpeg"),
    "video-to-mp4": (video_to_mp4, "video/mp4"),
    "webp-to-image": (webp_to_image, "image/png"),
    "webp-to-mp4": (webp_to_mp4, "video/mp4"),
}


def check_size(data):
    if not data:
        raise ApiError("Archivo vacío", 422)
    if len(data) > MAX_BYTES:
        raise ApiError(f"Máximo {MAX_BYTES // 1048576}MB", 413)


async def download(url):
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in HOSTS:
        raise ApiError("URL no permitida")
    data = bytearray()
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            async with client.stream("GET", url) as response:
                if response.status_code != 200:
                    raise ApiError(f"No se pudo descargar ({response.status_code})")
                async for chunk in response.aiter_bytes():
                    data += chunk
                    if len(data) > MAX_BYTES:
                        check_size(data)
    except httpx.HTTPError:
        raise ApiError("No se pudo descargar", 502)
    return bytes(data)


async def convert(name, data, size, quality):
    check_size(data)
    function, media_type = OPERATIONS[name]
    options = (size, quality) if name == "image-to-webp" else ()
    async with LIMIT:
        result = await function(data, *options)
    return Response(result, media_type=media_type)


api = FastAPI(title="Dix Media Converter", version="2.0.0")
api.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@api.exception_handler(ApiError)
async def api_error(request, error):
    return JSONResponse({"error": str(error)}, error.status)


@api.get("/")
async def root():
    return {"service": "Dix Media Converter", "endpoints": list(OPERATIONS)}


@api.get("/health")
async def health():
    return {"ok": True}


def register(name):
    async def from_file(
        file: UploadFile = File(...),
        size: int = Query(512, ge=32, le=1024),
        quality: int = Query(80, ge=10, le=100),
    ):
        return await convert(name, await file.read(MAX_BYTES + 1), size, quality)

    async def from_url(
        url: str,
        size: int = Query(512, ge=32, le=1024),
        quality: int = Query(80, ge=10, le=100),
    ):
        return await convert(name, await download(url), size, quality)

    api.add_api_route(f"/{name}", from_file, methods=["POST"], name=f"post-{name}")
    api.add_api_route(f"/{name}", from_url, methods=["GET"], name=f"get-{name}")


for operation in OPERATIONS:
    register(operation)


def gpu_check():
    return "ok"


if spaces:
    gpu_check = spaces.GPU(gpu_check)

with gr.Blocks(title="Dix Media Converter") as demo:
    gr.Markdown("# Dix Media Converter\n\n[Documentación](/api/docs)")
    gr.Button("Estado").click(gpu_check, outputs=gr.Textbox())

demo.launch(server_name="0.0.0.0", prevent_thread_lock=True)
demo.app.router.routes.insert(0, Mount("/api", app=api))
demo.block_thread()
