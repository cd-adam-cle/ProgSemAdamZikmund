"""Osobní SoundCloud -> MP3 stahovač.

Spuštění:  python app.py   a pak otevři http://localhost:8000
Vyžaduje ffmpeg v PATH (převod do MP3, když SoundCloud nenabídne MP3 přímo).
"""
import io
import os
import re
import shutil
import tempfile
from urllib.parse import urlparse

from flask import Flask, after_this_request, jsonify, request, send_file
from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadError

app = Flask(__name__, static_folder="static", static_url_path="")

ALLOWED_HOSTS = {"soundcloud.com", "www.soundcloud.com", "m.soundcloud.com", "on.soundcloud.com"}


def validate(url: str) -> str | None:
    """Vrátí chybovou hlášku, nebo None když je odkaz v pořádku."""
    try:
        parsed = urlparse(url)
    except ValueError:
        return "Neplatný odkaz."
    host = (parsed.hostname or "").lower()
    if parsed.scheme not in ("http", "https") or not host:
        return "Vlož celý odkaz začínající https://"
    if host.endswith("spotify.com"):
        return "Spotify nejde: streamy jsou chráněné DRM. Funguje jen SoundCloud."
    if host not in ALLOWED_HOSTS:
        return "Podporovaný je jen odkaz ze soundcloud.com."
    return None


def safe_name(title: str) -> str:
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", title).strip(" .")
    return (name or "track")[:150]


def ydl_opts(tmpdir: str | None = None) -> dict:
    opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        # Nejdřív přímé MP3, jinak nejlepší audio a převod přes ffmpeg.
        "format": "bestaudio[ext=mp3]/bestaudio/best",
    }
    if tmpdir:
        opts.update(
            outtmpl=os.path.join(tmpdir, "%(id)s.%(ext)s"),
            postprocessors=[
                {"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "0"},
                {"key": "FFmpegMetadata"},
            ],
        )
    return opts


@app.get("/")
def index():
    return app.send_static_file("index.html")


@app.get("/api/info")
def info():
    url = request.args.get("url", "").strip()
    if err := validate(url):
        return jsonify(error=err), 400
    try:
        with YoutubeDL(ydl_opts()) as ydl:
            data = ydl.extract_info(url, download=False)
    except DownloadError as e:
        return jsonify(error=f"Nepodařilo se načíst skladbu: {e}"), 502
    if data.get("_type") == "playlist":
        return jsonify(error="Tohle je playlist/profil. Vlož odkaz na jednu skladbu."), 400
    return jsonify(
        title=data.get("title"),
        artist=data.get("uploader"),
        duration=data.get("duration"),
        thumbnail=data.get("thumbnail"),
    )


@app.get("/api/download")
def download():
    url = request.args.get("url", "").strip()
    if err := validate(url):
        return jsonify(error=err), 400

    tmpdir = tempfile.mkdtemp(prefix="scdl-")

    @after_this_request
    def cleanup(response):
        shutil.rmtree(tmpdir, ignore_errors=True)
        return response

    try:
        with YoutubeDL(ydl_opts(tmpdir)) as ydl:
            data = ydl.extract_info(url, download=True)
    except DownloadError as e:
        return jsonify(error=f"Stažení selhalo: {e}"), 502
    if data.get("_type") == "playlist":
        return jsonify(error="Tohle je playlist/profil. Vlož odkaz na jednu skladbu."), 400

    files = [f for f in os.listdir(tmpdir) if f.endswith(".mp3")]
    if not files:
        return jsonify(error="MP3 se nepodařilo vytvořit (je nainstalovaný ffmpeg?)."), 500

    # Načteme do paměti, aby šel dočasný adresář hned smazat.
    with open(os.path.join(tmpdir, files[0]), "rb") as fh:
        buf = io.BytesIO(fh.read())
    return send_file(
        buf,
        mimetype="audio/mpeg",
        as_attachment=True,
        download_name=safe_name(data.get("title") or "track") + ".mp3",
    )


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 8000)))
