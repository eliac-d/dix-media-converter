---
title: Dix Media Converter
emoji: 🎬
colorFrom: blue
colorTo: green
sdk: docker
app_file: app.py
pinned: false
license: mit
---

# 🎬 Dix Media Converter

API REST de conversión multimedia para **Kiriti-Bot-MD**.  
Procesa video, audio e imágenes usando FFmpeg portable.

## Endpoints

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/` | Información del servicio |
| `GET` | `/health` | Healthcheck |
| `POST` | `/video-to-mp3` | Video (MP4/MOV/M4A) → MP3 |
| `POST` | `/video-to-webp` | Video → WebP animado (sticker WhatsApp) |
| `POST` | `/image-to-webp` | Imagen → WebP sticker (`size`, `quality`) |
| `POST` | `/audio-to-ogg` | Audio → Ogg Opus (PTT WhatsApp) |
| `POST` | `/audio-to-mp3` | Audio → MP3 |

Todos los endpoints `POST` aceptan `multipart/form-data` con el campo `file`.

## Ejecución

### Hugging Face Spaces (Docker)
Sube el repositorio y selecciona **SDK: Docker**. El `Dockerfile` instala FFmpeg y el puerto se toma de `PORT` (7860 por defecto).

### VPS / Local
```bash
pip install -r requirements.txt
python app.py