import { useEffect, useState } from "react";

const API_BASE = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/$/, "");
const HISTORY_KEY = "songvault_download_history_v1";

function formatDuration(sec) {
  if (!sec || Number.isNaN(Number(sec))) return "";
  const total = Math.floor(Number(sec));
  const m = Math.floor(total / 60);
  const s = String(total % 60).padStart(2, "0");
  return `${m}:${s}`;
}

export default function App() {
  const [query, setQuery] = useState("");
  const [quality, setQuality] = useState("192");
  const [results, setResults] = useState([]);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(false);
  const [downloadingId, setDownloadingId] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    try {
      const saved = JSON.parse(localStorage.getItem(HISTORY_KEY) || "[]");
      if (Array.isArray(saved)) setHistory(saved);
    } catch {
      setHistory([]);
    }
  }, []);

  const saveToHistory = (track) => {
    const entry = {
      id: track.id,
      title: track.title,
      artist: track.artist,
      quality,
      url: track.url,
      downloadedAt: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    };
    setHistory((prev) => {
      const updated = [entry, ...prev.filter((item) => item.id !== track.id)].slice(0, 10);
      localStorage.setItem(HISTORY_KEY, JSON.stringify(updated));
      return updated;
    });
  };

  const handleSearch = async (e) => {
    e.preventDefault();
    const trimmed = query.trim();
    if (trimmed.length < 2) return;

    setLoading(true);
    setError("");
    try {
      const res = await fetch(`${API_BASE}/api/search?q=${encodeURIComponent(trimmed)}`);
      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.detail || "Search failed");
      }
      const data = await res.json();
      setResults(data.results || []);
      if (!data.results?.length) {
        setError("No tracks found. Try another search term or paste a direct URL.");
      }
    } catch (err) {
      setError(err.message || "Could not connect to backend API.");
    } finally {
      setLoading(false);
    }
  };

  const handleDownload = (track) => {
    setDownloadingId(track.id);
    saveToHistory(track);

    const downloadUrl = `${API_BASE}/api/download?url=${encodeURIComponent(
      track.url
    )}&quality=${quality}`;

    const link = document.createElement("a");
    link.href = downloadUrl;
    link.setAttribute("download", `${track.title}.mp3`);
    document.body.appendChild(link);
    link.click();
    link.remove();

    setTimeout(() => setDownloadingId(null), 4500);
  };

  const clearHistory = () => {
    setHistory([]);
    localStorage.removeItem(HISTORY_KEY);
  };

  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100 px-4 py-6 pb-20 max-w-lg mx-auto">
      <header className="mb-6 flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white">SongVault</h1>
          <p className="text-xs text-zinc-400 mt-0.5">
            Search any track and save MP3 directly to phone storage
          </p>
        </div>
        <span className="text-[11px] font-semibold uppercase tracking-wider px-2.5 py-1 rounded-full bg-emerald-500/15 text-emerald-400 border border-emerald-500/30">
          PWA
        </span>
      </header>

      <form onSubmit={handleSearch} className="flex flex-col gap-3 mb-6">
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Song name, artist, or paste URL..."
          className="w-full rounded-xl bg-zinc-900 border border-zinc-800 px-4 py-3 text-sm text-zinc-100 placeholder:text-zinc-500 focus:outline-none focus:border-emerald-500 transition"
        />
        <div className="flex gap-2">
          <select
            value={quality}
            onChange={(e) => setQuality(e.target.value)}
            aria-label="Audio quality"
            className="rounded-xl bg-zinc-900 border border-zinc-800 px-3 py-2.5 text-sm text-zinc-300 focus:outline-none focus:border-emerald-500"
          >
            <option value="128">128 kbps</option>
            <option value="192">192 kbps (Balanced)</option>
            <option value="320">320 kbps (HQ)</option>
          </select>
          <button
            type="submit"
            disabled={loading || query.trim().length < 2}
            className="flex-1 rounded-xl bg-emerald-500 hover:bg-emerald-400 active:scale-[0.99] text-zinc-950 font-semibold py-2.5 text-sm transition disabled:opacity-50"
          >
            {loading ? "Searching..." : "Search"}
          </button>
        </div>
      </form>

      {error && (
        <div className="mb-5 rounded-xl border border-red-500/30 bg-red-500/10 px-4 py-3 text-sm text-red-300">
          {error}
        </div>
      )}

      {results.length > 0 && (
        <section className="mb-8">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-zinc-400 mb-3">
            Results ({results.length})
          </h2>
          <div className="flex flex-col gap-3">
            {results.map((track) => (
              <div
                key={track.id}
                className="flex items-center gap-3 bg-zinc-900/90 border border-zinc-800/90 rounded-2xl p-3"
              >
                <img
                  src={track.thumbnail}
                  alt={track.title}
                  loading="lazy"
                  className="w-16 h-16 rounded-xl object-cover shrink-0 bg-zinc-800"
                />
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-medium text-zinc-100 truncate">{track.title}</p>
                  <p className="text-xs text-zinc-400 truncate mt-0.5">
                    {track.artist}
                    {track.duration ? ` • ${formatDuration(track.duration)}` : ""}
                  </p>
                  <button
                    onClick={() => handleDownload(track)}
                    disabled={downloadingId === track.id}
                    className="mt-2.5 inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-zinc-100 text-zinc-950 text-xs font-semibold hover:bg-emerald-400 transition disabled:opacity-50"
                  >
                    {downloadingId === track.id ? "Preparing MP3..." : "Download MP3"}
                  </button>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {history.length > 0 && (
        <section>
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
              Recent Downloads
            </h2>
            <button
              onClick={clearHistory}
              className="text-xs text-zinc-500 hover:text-zinc-300 transition"
            >
              Clear
            </button>
          </div>
          <div className="flex flex-col gap-2">
            {history.map((item) => (
              <div
                key={`${item.id}-${item.downloadedAt}`}
                className="flex items-center justify-between gap-3 rounded-xl bg-zinc-900/50 border border-zinc-800/60 px-3.5 py-2.5"
              >
                <div className="min-w-0">
                  <p className="text-xs font-medium text-zinc-200 truncate">{item.title}</p>
                  <p className="text-[11px] text-zinc-500 truncate">
                    {item.artist} • {item.quality} kbps • {item.downloadedAt}
                  </p>
                </div>
                <button
                  onClick={() => handleDownload(item)}
                  className="shrink-0 text-xs font-medium text-emerald-400 hover:text-emerald-300"
                >
                  Again
                </button>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
