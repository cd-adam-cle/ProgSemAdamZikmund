"""Osobní SoundCloud -> MP3 stahovač (skladby i celé playlisty).

Lokálně:  python app.py   a pak otevři http://localhost:8000
Na Vercelu se `app` načte automaticky a stránku z public/ servíruje CDN.
"""
import os
import re
import shutil
import tempfile
from urllib.parse import quote, urlparse

from flask import Flask, Response, jsonify, request, send_from_directory
from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadError

HERE = os.path.dirname(os.path.abspath(__file__))
app = Flask(__name__, static_folder=None)

ALLOWED_HOSTS = {
    "soundcloud.com", "www.soundcloud.com", "m.soundcloud.com", "on.soundcloud.com",
    # Skladby v playlistu někdy přijdou jen jako odkaz na API.
    "api.soundcloud.com", "api-v2.soundcloud.com",
}
MAX_PLAYLIST = 500


def ffmpeg_path() -> str | None:
    """Systémový ffmpeg, jinak ten přibalený v balíčku imageio-ffmpeg (Vercel)."""
    if shutil.which("ffmpeg"):
        return None
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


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
        "cachedir": False,
        # Nejdřív přímé MP3, jinak nejlepší audio a převod přes ffmpeg.
        "format": "bestaudio[ext=mp3]/bestaudio/best",
    }
    if ff := ffmpeg_path():
        opts["ffmpeg_location"] = ff
    if tmpdir:
        opts.update(
            noplaylist=True,
            outtmpl=os.path.join(tmpdir, "%(id)s.%(ext)s"),
            postprocessors=[
                {"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "0"},
                {"key": "FFmpegMetadata"},
            ],
        )
    else:
        # U playlistu stačí seznam skladeb, ne plná metadata každé z nich.
        opts["extract_flat"] = "in_playlist"
    return opts


@app.get("/")
def index():
    return send_from_directory(os.path.join(HERE, "public"), "index.html")


@app.get("/api/info")
def info():
    url = request.args.get("url", "").strip()
    if err := validate(url):
        return jsonify(error=err), 400
    try:
        with YoutubeDL(ydl_opts()) as ydl:
            data = ydl.extract_info(url, download=False)
    except DownloadError as e:
        return jsonify(error=f"Nepodařilo se načíst odkaz: {e}"), 502

    if data.get("_type") == "playlist":
        tracks = [
            {"url": e.get("url") or e.get("webpage_url"), "title": e.get("title")}
            for e in (data.get("entries") or [])
            if e and (e.get("url") or e.get("webpage_url"))
        ][:MAX_PLAYLIST]
        if not tracks:
            return jsonify(error="V playlistu nejsou žádné dostupné skladby."), 404
        return jsonify(
            type="playlist",
            title=data.get("title"),
            artist=data.get("uploader"),
            tracks=tracks,
        )
    return jsonify(
        type="track",
        title=data.get("title"),
        artist=data.get("uploader"),
        duration=data.get("duration"),
        thumbnail=data.get("thumbnail"),
    )


@app.get("/api/download")
def download():
    """Stáhne jednu skladbu a pošle ji jako MP3."""
    url = request.args.get("url", "").strip()
    if err := validate(url):
        return jsonify(error=err), 400

    tmpdir = tempfile.mkdtemp(prefix="scdl-")
    try:
        with YoutubeDL(ydl_opts(tmpdir)) as ydl:
            data = ydl.extract_info(url, download=True)
        files = [f for f in os.listdir(tmpdir) if f.endswith(".mp3")]
        if data.get("_type") == "playlist" or not files:
            shutil.rmtree(tmpdir, ignore_errors=True)
            return jsonify(error="MP3 se nepodařilo vytvořit."), 500
    except DownloadError as e:
        shutil.rmtree(tmpdir, ignore_errors=True)
        return jsonify(error=f"Stažení selhalo: {e}"), 502
    except Exception:
        shutil.rmtree(tmpdir, ignore_errors=True)
        raise

    path = os.path.join(tmpdir, files[0])

    if request.args.get("check"):
        # Diagnostika: ověří stažení i převod, ale soubor neposílá.
        size = os.path.getsize(path)
        shutil.rmtree(tmpdir, ignore_errors=True)
        return jsonify(title=data.get("title"), bytes=size)

    def stream():
        # Posíláme po kouscích: streamovaná odpověď nemá na Vercelu limit 4,5 MB.
        try:
            with open(path, "rb") as fh:
                while chunk := fh.read(256 * 1024):
                    yield chunk
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)

    name = safe_name(data.get("title") or "track") + ".mp3"
    return Response(
        stream(),
        mimetype="audio/mpeg",
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}",
            "Cache-Control": "no-store",
        },
    )


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 8000)))
