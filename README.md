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

# Dix Media Converter

API de conversión multimedia para Kiriti-Bot-MD.

Base: `https://deylin-eliac-dix.hf.space/api`

Cada ruta acepta `POST` (campo `file`) y `GET` (`?url=` desde cdn.dixhub.one o cdn.dix.lat).

| Ruta | Resultado |
|---|---|
| `/video-to-mp3` | MP3 |
| `/audio-to-mp3` | MP3 |
| `/audio-to-ogg` | Nota de voz Ogg Opus |
| `/video-to-webp` | Sticker animado |
| `/image-to-webp` | Sticker |
| `/video-to-image` | JPG |
| `/video-to-mp4` | MP4 compatible |
| `/webp-to-image` | PNG desde sticker |
| `/webp-to-mp4` | MP4 desde sticker animado |
