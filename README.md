# Hanni Downloader

Tool de descargas con UI web, integrada con el blog de Hanni.

## Características

- Soporta YouTube, Twitter/X, TikTok, y cualquier plataforma que yt-dlp soporte
- Formatos: Video, Audio (MP3), Video + Audio
- UI web con estilo magazine B&W Japanese/Korean
- Descarga automática a carpeta configurada

## Requisitos

```bash
pip install flask
pip install yt-dlp
```

## Uso

```bash
# Editar DOWNLOADS_DIR en app.py si quieres otra ubicación
# Por defecto: /mnt/c/Users/alexlocal/Videos (Windows via WSL)

python3 app.py
```

Luego abre http://localhost:5000/downloads

## API

```bash
# Iniciar descarga
curl -X POST http://localhost:5000/api/download \
  -H "Content-Type: application/json" \
  -d '{"url":"https://youtube.com/...", "format":"video"}'

# Ver estado de jobs
curl http://localhost:5000/api/jobs
```

## Formatos disponibles

- `video` - Solo video (MP4)
- `audio` - Solo audio (MP3)
- `video_audio` - Video con audio (MP4)
