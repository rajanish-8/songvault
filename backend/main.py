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


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "SongVault API"}


@app.get("/api/search")
def search_songs(q: str = Query(..., min_length=2, description="Song name, artist, or URL")):
    """Search by song name or resolve a direct URL."""
    query = q.strip()
    search_target = query if query.startswith(("http://", "https://")) else f"ytsearch8:{query}"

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
                vid_id = entry.get("id")
                if not vid_id:
                    continue
                raw_url = str(entry.get("url") or "")
                track_url = (
                    raw_url
                    if raw_url.startswith("http")
                    else f"https://www.youtube.com/watch?v={vid_id}"
                )
                results.append(
                    {
                        "id": vid_id,
                        "title": entry.get("title") or "Unknown Title",
                        "artist": entry.get("uploader") or entry.get("channel") or "Unknown Artist",
                        "duration": entry.get("duration"),
                        "thumbnail": entry.get("thumbnail")
                        or f"https://i.ytimg.com/vi/{vid_id}/hqdefault.jpg",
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
    """Extract best audio, convert to MP3, and stream as attachment to phone storage."""
    job_dir = TEMP_DIR / str(uuid.uuid4())
    job_dir.mkdir(parents=True, exist_ok=True)

    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": str(job_dir / "%(title)s.%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": quality,
            },
            {
                "key": "FFmpegMetadata",
                "add_metadata": True,
            },
        ],
    }

    secret_cookies = Path("/etc/secrets/cookies.txt")
    if secret_cookies.exists():
        # Copy to job_dir because Render mounts /etc/secrets as read-only
        local_cookies = job_dir / "cookies.txt"
        shutil.copyfile(secret_cookies, local_cookies)
        ydl_opts["cookiefile"] = str(local_cookies)
        ydl_opts["extractor_args"] = {"youtube": {"player_client": ["web", "tv"]}}
    else:
        ydl_opts["extractor_args"] = {
            "youtube": {"player_client": ["android", "ios", "tv", "web"]}
        }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            base_path = Path(ydl.prepare_filename(info))
            mp3_path = base_path.with_suffix(".mp3")

            if not mp3_path.exists():
                mp3_files = list(job_dir.glob("*.mp3"))
                if not mp3_files:
                    raise HTTPException(status_code=500, detail="MP3 conversion failed.")
                mp3_path = mp3_files[0]

            safe_name = f"{sanitize_filename(info.get('title', 'song'))}.mp3"

        background_tasks.add_task(cleanup_dir, job_dir)
        return FileResponse(
            path=str(mp3_path),
            media_type="audio/mpeg",
            filename=safe_name,
        )
    except HTTPException:
        cleanup_dir(job_dir)
        raise
    except Exception as e:
        cleanup_dir(job_dir)
        raise HTTPException(status_code=500, detail=f"Download failed: {str(e)}")