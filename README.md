# NEO56 Music Downloader — Skill & Tools

![Mockup NEO56 Music Downloader](mockup-aplikasi.png)

Tools download audio YouTube (MP3/WAV) dan thumbnail, dalam dua bentuk:

- **GUI** (`scripts/youtube_music_downloader_gui.py`) — aplikasi desktop Tkinter untuk PC: paste link batch atau scan channel, centang video di antrian, atur limit jumlah, format MP3/WAV, mode audio/thumbnail/keduanya, tombol Stop.
- **CLI** (`scripts/yt_music_cli.py`) — versi headless untuk terminal dan agen AI, dengan fitur yang sama plus pilihan nomor (`--select 1,3,5-8`), `--scan`, `--dry-run`, dan laporan JSON.

Repo ini juga berisi `SKILL.md` + `skill.yaml` supaya tools ini bisa dipasang sebagai skill agen AI (Muse).

## Prasyarat

- Python 3.10+
- `pip install yt-dlp`
- `ffmpeg` terpasang dan masuk PATH

## Cara pakai GUI

```bash
python scripts/youtube_music_downloader_gui.py
```

1. Paste link video (satu per baris), atau paste link channel lalu klik **Scan Channel**.
2. Centang video yang mau didownload di daftar antrian.
3. Atur **Max** (0 = tanpa batas), mode unduh, dan format, lalu klik **Download**.

## Cara pakai CLI

```bash
# Lihat daftar video channel tanpa download
python scripts/yt_music_cli.py --scan --max 20 "https://youtube.com/@channel"

# Download audio satu video
python scripts/yt_music_cli.py "https://youtu.be/xxxx" --format mp3 --out ~/Downloads/Music

# Download nomor pilihan dari channel, audio + thumbnail
python scripts/yt_music_cli.py "https://youtube.com/@channel" --select 1,3,5-8 --mode both
```

## Perilaku penting

- File yang sudah ada di folder tujuan **dilewati** (skip), tidak didownload ulang dan tidak menumpuk duplikat.
- Satu link gagal tidak membatalkan seluruh antrian.
- Kalau format audio opus ditolak YouTube dengan **403 Forbidden**, script otomatis mencoba sekali lagi dengan format 140 (m4a).
- Thumbnail yang aslinya `.webp` diubah sendiri ke `.jpg` memakai ffmpeg.
- Download yang dihentikan meninggalkan file `.part` supaya bisa dilanjutkan (resume).
- MP3 320 kbps adalah hasil convert; kualitasnya tidak melebihi kualitas sumber aslinya.

## Lisensi

MIT — lihat [LICENSE](LICENSE). Dibuat oleh NEO56 Studio.

Gunakan hanya untuk konten yang kamu miliki atau yang kamu punya izin untuk mengunduhnya.
