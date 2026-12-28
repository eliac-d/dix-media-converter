---
title: Dix Media API
emoji: 🎬
colorFrom: blue
colorTo: green
sdk: gradio
sdk_version: 5.0.0
app_file: app.py
pinned: false
license: mit
---

# 🎬 Dix Media API

API REST de conversión multimedia para **Kiriti-Bot-MD** (Dix).  
Desplegada en Hugging Face Spaces. Procesa video, audio e imágenes usando FFmpeg en el servidor.

## Endpoints

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/` | Info del servicio |
| `GET` | `/health` | Healthcheck |
| `POST` | `/video-to-mp3` | Video (MP4/MOV/M4A) → MP3 |
| `POST` | `/video-to-webp` | Video → WebP animado (sticker WhatsApp) |
| `POST` | `/image-to-webp` | Imagen → WebP sticker (query: `size`, `quality`) |
| `POST` | `/audio-to-ogg` | Audio → Ogg Opus (PTT WhatsApp) |
| `POST` | `/audio-to-mp3` | Audio → MP3 |

Todos los endpoints `POST` aceptan `multipart/form-data` con campo `file`.

## Ejemplo de uso (Node.js)

```javascript
const HF_API = 'https://deylin-eliac-dix.hf.space';

async function videoToMp3(buffer) {
  const form = new FormData();
  form.append('file', new Blob([buffer]), 'video.mp4');
  const res = await fetch(`${HF_API}/video-to-mp3`, { method: 'POST', body: form });
  if (!res.ok) throw new Error(`API ${res.status}`);
  return Buffer.from(await res.arrayBuffer());
}

async function stickerFromImage(buffer, size = 512) {
  const form = new FormData();
  form.append('file', new Blob([buffer]), 'img.jpg');
  const res = await fetch(`${HF_API}/image-to-webp?size=${size}&quality=80`, {
    method: 'POST', body: form
  });
  return Buffer.from(await res.arrayBuffer());
}