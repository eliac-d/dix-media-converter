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

API REST de conversión multimedia para **Kiriti-Bot-MD**.

## Endpoints

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/` | Info del servicio |
| GET | `/health` | Healthcheck |
| POST | `/video-to-mp3` | Video → MP3 |
| POST | `/video-to-webp` | Video → WebP animado |
| POST | `/image-to-webp` | Imagen → WebP sticker |
| POST | `/audio-to-ogg` | Audio → Ogg Opus |
| POST | `/audio-to-mp3` | Audio → MP3 |

Docs interactivas: `/docs` · ReDoc: `/redoc` · UI: `/ui`

## Ejecución

- **HF Spaces**: sube el repo, SDK Gradio.
- **VPS/Local**: `pip install -r requirements.txt && python app.py`
- **Docker**: `docker build -t dix-media . && docker run -p 7860:7860 dix-media`
- **Termux**: `pkg install ffmpeg python && pip install -r requirements.txt && python app.py`

## Ejemplo (Node.js)

```javascript
const API = 'https://deylin-eliac-dix.hf.space';

async function convert(endpoint, buffer, filename) {
  const form = new FormData();
  form.append('file', new Blob([buffer]), filename);
  const res = await fetch(`${API}/${endpoint}`, { method: 'POST', body: form });
  if (!res.ok) throw new Error(`API ${res.status}`);
  return Buffer.from(await res.arrayBuffer());
}

// Uso
const mp3   = await convert('video-to-mp3', videoBuffer, 'video.mp4');
const webp  = await convert('image-to-webp?size=512&quality=80', imgBuffer, 'img.jpg');
const ogg   = await convert('audio-to-ogg', audioBuffer, 'audio.mp3');