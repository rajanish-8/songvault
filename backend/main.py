import os
import re
import uuid
import shutil
from pathlib import Path
from fastapi import FastAPI, HTTPException, BackgroundTasks, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
import yt_dlp

app = FastAPI(title="SongVault API", version="1.0.0")

raw_origins = os.getenv("ALLOWED_ORIGINS", "*")
allowed_origins = [o.strip() for o in raw_origins.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "OPTIONS"],
    allow_headers=["*"],
)

TEMP_DIR = Path("/tmp/songvault_downloads")
TEMP_DIR.mkdir(parents=True, exist_ok=True)


def sanitize_filename(name: str) -> str:
    cleaned = re.sub(r'[\\/*?:"<>|]', "", name).strip()
    return cleaned[:120] or "track"


def cleanup_dir(path: Path) -> None:
    shutil.rmtree(path, ignore_errors=True)


def extract_thumbnail(entry: dict) -> str:
    if entry.get("thumbnail"):
        return entry["thumbnail"]
    thumbs = entry.get("thumbnails") or []
    if isinstance(thumbs, list) and thumbs:
        return thumbs[-1].get("url", "")
    return ""


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "SongVault API", "source": "soundcloud"}


@app.get("/api/search")
def search_songs(q: str = Query(..., min_length=2, description="Song name, artist, or URL")):
    """Search SoundCloud by song name or resolve a direct URL."""
    query = q.strip()
    search_target = query if query.startswith(("http://", "https://")) else f"scsearch8:{query}"

    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": True,
        "skip_download": True,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(search_target, download=False)
            entries = info.get("entries", [info]) if info else []
            results = []
            for entry in entries:
                if not entry:
                    continue
                track_url = entry.get("webpage_url") or entry.get("url") or ""
                if not str(track_url).startswith("http"):
                    continue
                results.append(
                    {
                        "id": str(entry.get("id") or track_url),
                        "title": entry.get("title") or "Unknown Title",
                        "artist": entry.get("uploader") or entry.get("channel") or "SoundCloud Artist",
                        "duration": entry.get("duration"),
                        "thumbnail": extract_thumbnail(entry),
                        "url": track_url,
                    }
                )
            return {"results": results}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")


@app.get("/api/download")
def download_song(
    background_tasks: BackgroundTasks,
    url: str = Query(..., description="Track URL to extract audio from"),
    quality: str = Query("192", pattern="^(128|192|320)$"),
):
    """Download native audio directly from SoundCloud without slow FFmpeg re-encoding."""
    job_dir = TEMP_DIR / str(uuid.uuid4())
    job_dir.mkdir(parents=True, exist_ok=True)

    ydl_opts = {
        "format": "ba[acodec^=mp3]/ba[ext=m4a]/bestaudio/best",
        "outtmpl": str(job_dir / "%(title)s.%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "concurrent_fragment_downloads": 4,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            file_path = Path(ydl.prepare_filename(info))

            if not file_path.exists():
                files = [f for f in job_dir.iterdir() if f.is_file()]
                if not files:
                    raise HTTPException(status_code=500, detail="Audio download failed.")
                file_path = files[0]

            ext = file_path.suffix.lstrip(".") or "mp3"
            safe_name = f"{sanitize_filename(info.get('title', 'song'))}.{ext}"

        media_types = {
            "mp3": "audio/mpeg",
            "m4a": "audio/mp4",
            "opus": "audio/opus",
            "ogg": "audio/ogg",
        }
        media_type = media_types.get(ext.lower(), "application/octet-stream")

        background_tasks.add_task(cleanup_dir, job_dir)
        return FileResponse(
            path=str(file_path),
            media_type=media_type,
            filename=safe_name,
        )
    except HTTPException:
        cleanup_dir(job_dir)
        raise
    except Exception as e:
        cleanup_dir(job_dir)
        err_msg = str(e)
        if "DRM protected" in err_msg:
            raise HTTPException(
                status_code=403,
                detail="This track is DRM-protected on SoundCloud. Please try another search result.",
            )
        raise HTTPException(status_code=500, detail=f"Download failed: {err_msg}")