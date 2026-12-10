# SongVault — Full-Stack MP3 Downloader PWA

A mobile-first full-stack web application that searches for tracks, converts audio to MP3 on the backend using FastAPI + `yt-dlp` + `ffmpeg`, and triggers a native download directly to your phone's storage.

## Project Structure

```text
songvault/
├── docker-compose.yml
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── main.py
└── frontend/
    ├── index.html
    ├── package.json
    ├── tailwind.config.js
    ├── postcss.config.js
    ├── vite.config.js
    ├── vercel.json
    ├── public/
    │   ├── manifest.json
    │   ├── sw.js
    │   ├── icon-192.svg
    │   └── icon-512.svg
    └── src/
        ├── App.jsx
        ├── index.css
        └── main.jsx
```

## Local Development

### 1. Run the Backend (Docker)
```bash
docker compose up --build
```
The API will be available at `http://localhost:8000` (health check: `http://localhost:8000/api/health`).

### 2. Run the Frontend
```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```
Open `http://localhost:5173` in your browser (or your local network IP on your phone).

## Production Deployment

1. **Backend (Railway or Render):**
   - Push this repository to GitHub.
   - Create a new Web Service pointing to the `backend/` directory using `Dockerfile`.
   - Set `ALLOWED_ORIGINS` to your Vercel frontend URL (e.g., `https://songvault.vercel.app`).
2. **Frontend (Vercel):**
   - Import the same GitHub repository in Vercel and set the Root Directory to `frontend`.
   - Add environment variable `VITE_API_URL` pointing to your deployed backend URL.
3. **Install on Phone:**
   - Open your Vercel URL in Chrome (Android) or Safari (iOS) and tap **Add to Home Screen**.
