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