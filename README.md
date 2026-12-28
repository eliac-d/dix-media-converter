<pre>
---
title: Dix Media Converter
emoji: 🎬
colorFrom: blue
colorTo: green
sdk: gradio
sdk_version: 5.0.0
app_file: app.py
pinned: false
license: mit
---

# 🎬 Dix Media Converter

API REST de conversión multimedia para **Kiriti-Bot-MD** (Dix).  
Desplegada en Hugging Face Spaces, VPS, Docker o Termux. Procesa video, audio e imágenes con FFmpeg.

## Endpoints

| Método | Ruta | Descripción |
|--------|------|-------------|
| GET  | `/`              | Información del servicio |
| GET  | `/health`        | Healthcheck |
| POST | `/video-to-mp3`  | Video (MP4/MOV/M4A) → MP3 |
| POST | `/video-to-webp` | Video → WebP animado (sticker WhatsApp) |
| POST | `/image-to-webp` | Imagen → WebP sticker (`?size=&quality=`) |
| POST | `/audio-to-ogg`  | Audio → Ogg Opus (PTT WhatsApp) |
| POST | `/audio-to-mp3`  | Audio → MP3 |

Todos los endpoints `POST` aceptan `multipart/form-data` con el campo `file`.

## Documentación interactiva

- Swagger UI: `/docs`
- ReDoc: `/redoc`
- UI Gradio: `/ui`

## Ejemplos de uso

### cURL

~~~bash
curl -X POST "https://deylin-eliac-dix.hf.space/video-to-mp3" \
  -F "file=@video.mp4" -o audio.mp3

curl -X POST "https://deylin-eliac-dix.hf.space/image-to-webp?size=512&quality=80" \
  -F "file=@foto.jpg" -o sticker.webp

curl -X POST "https://deylin-eliac-dix.hf.space/audio-to-ogg" \
  -F "file=@audio.mp3" -o nota.ogg
~~~

### Node.js (Kiriti-Bot-MD)

~~~javascript
const API = 'https://deylin-eliac-dix.hf.space';

async function convert(endpoint, buffer, filename) {
  const form = new FormData();
  form.append('file', new Blob([buffer]), filename);
  const res = await fetch(`${API}/${endpoint}`, { method: 'POST', body: form });
  if (!res.ok) throw new Error(`API ${res.status}`);
  return Buffer.from(await res.arrayBuffer());
}

const mp3 = await convert('video-to-mp3', videoBuffer, 'video.mp4');
const webp = await convert('image-to-webp?size=512&quality=80', imgBuffer, 'foto.jpg');
const ogg = await convert('audio-to-ogg', audioBuffer, 'audio.mp3');
const anim = await convert('video-to-webp', videoBuffer, 'video.mp4');
~~~

### Python

~~~python
import requests

with open("video.mp4", "rb") as f:
    r = requests.post(
        "https://deylin-eliac-dix.hf.space/video-to-mp3",
        files={"file": f}
    )
open("audio.mp3", "wb").write(r.content)
~~~

## Ejecución

### Hugging Face Spaces (recomendado)

1. Sube este repositorio a GitHub.
2. En Hugging Face, crea un Space con **SDK: Gradio**.
3. En **Settings → Repository**, vincula este repo de GitHub.
4. El Space se construye automáticamente y expone la API en `https://<usuario>-<space>.hf.space`.

### VPS / Local

~~~bash
pip install -r requirements.txt
python app.py
~~~

La API escucha en `http://0.0.0.0:7860` por defecto. Cambia el puerto con `PORT`.

### Docker

~~~bash
docker build -t dix-media .
docker run -p 7860:7860 dix-media
~~~

### Termux (Android)

~~~bash
pkg install ffmpeg python
pip install -r requirements.txt
export IMAGEIO_FFMPEG_EXE=$(command -v ffmpeg)
python app.py
~~~

### Windows / macOS

~~~bash
pip install -r requirements.txt
python app.py
~~~

`imageio-ffmpeg` descarga automáticamente el binario de FFmpeg para tu sistema operativo.

## Variables de entorno

| Variable         | Default   | Descripción |
|------------------|-----------|-------------|
| `PORT`           | `7860`    | Puerto del servidor |
| `MAX_BYTES`      | `52428800` | Tamaño máximo de archivo (bytes) |
| `MAX_DURATION`   | `25`      | Duración máxima (segundos) para WebP animado y Ogg |
| `FFMPEG_TIMEOUT` | `60`      | Timeout por conversión (segundos) |
| `CONCURRENCY`    | `4`       | Conversiones simultáneas |
| `STICKER_SIZE`   | `512`     | Tamaño del sticker WebP (px) |
| `STICKER_FPS`    | `10`      | FPS del WebP animado |
| `STICKER_QUALITY`| `80`      | Calidad inicial del WebP |
| `STICKER_MAX_KB` | `800`     | Tamaño máximo del sticker (KB) |

## Respuestas de error

~~~json
{
  "error": "Archivo demasiado grande (máx 50MB)",
  "type": "invalid_input"
}
~~~

| Código | Tipo | Significado |
|--------|------|-------------|
| `400` | `conversion` | Error interno de FFmpeg |
| `422` | `invalid_input` | Archivo vacío o que excede el límite |
| `500` | — | Error inesperado del servidor |

## Límites

- Tamaño máximo: **50 MB**
- Duración máxima (WebP animado y Ogg): **25 s**
- Concurrencia: **4 conversiones simultáneas**
- Timeout por conversión: **60 s**

## Características técnicas

- **FastAPI** — API REST con validación automática y Swagger
- **Gradio** — Mount + UI mínima compatible con HF Spaces
- **asyncio** — Subprocesos FFmpeg no bloqueantes con semáforo
- **imageio-ffmpeg** — Binario portable multiplataforma (fallback)
- **Perfiles en cascada** — Reintenta con menor FPS/calidad si el sticker supera 800 KB
- **Detección por magic bytes** — Funciona aunque la extensión sea incorrecta
- **Temp dir aislado** — Limpieza automática tras cada conversión
- **CORS abierto** — Consumible desde cualquier cliente HTTP

## Estructura del proyecto

~~~text
dix-media-converter/
├── app.py             # Todo el código (API + FFmpeg + servicios)
├── requirements.txt   # Dependencias Python
├── packages.txt       # Dependencias del sistema (FFmpeg en HF Spaces)
├── Dockerfile         # Despliegue en contenedor
└── README.md          # Este archivo
~~~

## Stack

- Python 3.11+
- FastAPI · Uvicorn · Gradio
- FFmpeg (libmp3lame · libopus · libwebp · libwebp_anim)

## Licencia

MIT

## Autor

**Powered by Dix** — [github.com/eliac-d/dix-media-converter](https://github.com/eliac-d/dix-media-converter)
</pre>