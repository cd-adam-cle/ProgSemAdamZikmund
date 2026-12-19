# SoundCloud → MP3

Osobní webová stránka: vložíš odkaz na skladbu nebo playlist ze SoundCloudu a stáhne se jako MP3 (playlist po jednotlivých skladbách).

## Spuštění

Potřebuješ Python 3.10+. ffmpeg se použije systémový, jinak ten přibalený v balíčku imageio-ffmpeg.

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

- Funguje na skladby i playlisty ze soundcloud.com. U playlistu prohlížeč při prvním stažení požádá o povolení stahovat víc souborů.
- Nasazení na Vercel: projekt s Root Directory `soundcloud-dl`, nic dalšího není potřeba nastavovat.
- Spotify podporované není, jeho streamy jsou chráněné DRM.
- Stahuj jen hudbu, na kterou máš právo (vlastní tvorba, volné stažení, Creative Commons).
