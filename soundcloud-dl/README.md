# SoundCloud → MP3

Osobní webová stránka: vložíš odkaz na skladbu ze SoundCloudu a stáhne se jako MP3.

## Spuštění

Potřebuješ Python 3.10+ a [ffmpeg](https://ffmpeg.org/download.html) v PATH.

```bash
cd soundcloud-dl
python -m venv .venv
.venv\Scripts\activate        # Windows  (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt
python app.py
```

Pak otevři <http://localhost:8000>.

Když stahování přestane fungovat, aktualizuj yt-dlp: `pip install -U yt-dlp`.

## Poznámky

- Funguje jen na jednotlivé skladby ze soundcloud.com (ne playlisty).
- Spotify podporované není, jeho streamy jsou chráněné DRM.
- Stahuj jen hudbu, na kterou máš právo (vlastní tvorba, volné stažení, Creative Commons).
