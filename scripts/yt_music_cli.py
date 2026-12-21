# -*- coding: utf-8 -*-
# =============================================================
#  YouTube Music Downloader — CLI (versi headless untuk Muse)
#  Pasangan GUI: youtube_music_downloader_gui.py (Tkinter, untuk PC)
#  Prasyarat: pip install yt-dlp  +  ffmpeg di PATH
#
#  Contoh:
#    python yt_music_cli.py --scan "https://youtube.com/@channel" --max 20
#    python yt_music_cli.py "https://youtu.be/xxxx" --format mp3 --out ~/Downloads/Music
#    python yt_music_cli.py "https://youtube.com/@channel" --select 1,3,5-8 --mode both
# =============================================================

import argparse
import json
import os
import re
import shutil
import subprocess
import sys

try:
    import yt_dlp
except ImportError:
    print("yt-dlp belum terpasang. Jalankan dulu:  pip install yt-dlp")
    sys.exit(1)

CHANNEL_RE = re.compile(r"youtube\.com/(@|channel/|c/|user/)", re.I)
TAB_RE = re.compile(r"/(videos|shorts|streams|featured|playlists)([/?#].*)?$", re.I)
VIDEO_ID_RE = re.compile(
    r"(?:youtube\.com/(?:watch\?[^#]*v=|shorts/|live/|embed/)|youtu\.be/)"
    r"([A-Za-z0-9_-]{6,})", re.I)


def video_key(url):
    m = VIDEO_ID_RE.search(url or "")
    return "id:" + m.group(1) if m else (url or "").strip()


def parse_select(text):
    """'1,3,5-8' -> {1,3,5,6,7,8} (1-based). Kosong -> None."""
    if not text:
        return None
    out = set()
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            out.update(range(int(a), int(b) + 1))
        else:
            out.add(int(part))
    return out


def expand(url, max_items=0):
    """Satu URL -> daftar (url, judul). Channel tanpa tab diarahkan ke /videos."""
    u = url.split("?")[0].rstrip("/") if CHANNEL_RE.search(url) else url
    if CHANNEL_RE.search(u) and not TAB_RE.search(u):
        u += "/videos"
    opts = {"quiet": True, "no_warnings": True, "extract_flat": "in_playlist"}
    if max_items:
        opts["playlistend"] = max_items
    with yt_dlp.YoutubeDL(opts) as y:
        info = y.extract_info(u, download=False)
    if info is None:
        raise RuntimeError("info kosong")
    entries = [e for e in (info.get("entries") or [info]) if e]
    out = []
    for e in entries:
        eu = e.get("webpage_url") or e.get("url") or url
        if eu and not eu.startswith("http"):
            eu = "https://www.youtube.com/watch?v=" + eu
        out.append((eu, e.get("title") or "(tanpa judul)"))
    return out


def already_done(outdir, title, fmt, mode):
    from yt_dlp.utils import sanitize_filename
    stem = sanitize_filename(title or "").strip() or "video"
    targets = []
    if mode != "thumb":
        targets.append(f"{stem}.{fmt}")
    if mode != "audio":
        targets.append(f"{stem}.jpg")
    return bool(targets) and all(
        os.path.isfile(os.path.join(outdir, t))
        and os.path.getsize(os.path.join(outdir, t)) > 0
        for t in targets)


def convert_thumb(outdir, title):
    """yt-dlp tidak menjalankan postprocessor saat skip_download, jadi
    thumbnail .webp/.png diubah ke .jpg sendiri pakai ffmpeg."""
    from yt_dlp.utils import sanitize_filename
    stem = sanitize_filename(title or "").strip() or "video"
    jpg = os.path.join(outdir, stem + ".jpg")
    if os.path.isfile(jpg):
        return
    for ext in (".webp", ".png", ".jpeg"):
        src = os.path.join(outdir, stem + ext)
        if os.path.isfile(src):
            r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src, jpg])
            if r.returncode == 0 and os.path.isfile(jpg):
                os.remove(src)
            return


def main():
    ap = argparse.ArgumentParser(
        description="Download audio/thumbnail YouTube (batch, playlist, scan channel)")
    ap.add_argument("urls", nargs="+", help="link video / playlist / channel")
    ap.add_argument("--scan", action="store_true",
                    help="hanya tampilkan daftar video, tidak download")
    ap.add_argument("--select", default="",
                    help="pilih nomor dari hasil ekspansi, mis. 1,3,5-8 "
                         "(pakai dengan satu link channel/playlist)")
    ap.add_argument("--max", type=int, default=0,
                    help="maksimal jumlah video (0 = tanpa batas)")
    ap.add_argument("--format", choices=["mp3", "wav"], default="mp3")
    ap.add_argument("--mode", choices=["audio", "thumb", "both"], default="audio",
                    help="audio saja, thumbnail saja, atau keduanya")
    ap.add_argument("--out", default=os.path.join(
        os.path.expanduser("~"), "Downloads", "Music"), help="folder tujuan")
    ap.add_argument("--dry-run", action="store_true",
                    help="tampilkan antrian akhir tanpa download")
    ap.add_argument("--report", default="",
                    help="tulis laporan JSON (done/skipped/failed) ke file ini")
    args = ap.parse_args()

    select = parse_select(args.select)

    # ekspansi + dedupe per ID video, satu link gagal tidak membatalkan semua
    videos, seen, failed = [], set(), []
    for url in args.urls:
        try:
            items = expand(url, args.max if len(args.urls) == 1 else 0)
        except Exception as ex:
            failed.append({"url": url, "error": str(ex)})
            print(f"[GAGAL baca link] {url} -> {ex}")
            continue
        if select and len(items) > 1:
            items = [it for i, it in enumerate(items, 1) if i in select]
        for eu, title in items:
            k = video_key(eu)
            if k not in seen:
                seen.add(k)
                videos.append((eu, title))
    if args.max and len(videos) > args.max:
        print(f"Limit max: {args.max} video ({len(videos) - args.max} dilewati).")
        videos = videos[:args.max]

    print(f"Total antrian: {len(videos)} video")
    for i, (eu, title) in enumerate(videos, 1):
        print(f"{i:4d}. {title}  {eu}")

    if args.scan or args.dry_run:
        return 0 if videos else 1

    if not shutil.which("ffmpeg"):
        print("ffmpeg tidak ditemukan di PATH. Convert MP3/WAV dan "
              "thumbnail butuh ffmpeg.")
        return 1
    if not videos:
        print("Tidak ada video diproses.")
        return 1

    os.makedirs(args.out, exist_ok=True)
    pps = []
    if args.mode != "thumb":
        pps.append({"key": "FFmpegExtractAudio",
                    "preferredcodec": args.format,
                    "preferredquality": "320" if args.format == "mp3" else "0"})
    opts = {"format": "bestaudio/best",
            "outtmpl": os.path.join(args.out, "%(title)s.%(ext)s"),
            "quiet": True, "no_warnings": True, "noprogress": True,
            "postprocessors": pps}
    if args.mode != "audio":
        opts["writethumbnail"] = True
        pps.append({"key": "FFmpegThumbnailsConvertor", "format": "jpg"})
    if args.mode == "thumb":
        opts["skip_download"] = True

    done, skipped = [], []
    with yt_dlp.YoutubeDL(opts) as y:
        for i, (eu, title) in enumerate(videos, 1):
            print(f"[{i}/{len(videos)}] {title}")
            if already_done(args.out, title, args.format, args.mode):
                print("    [skip] sudah ada di folder")
                skipped.append({"url": eu, "title": title})
                continue
            try:
                try:
                    y.download([eu])
                except Exception as ex:
                    # Format opus bestaudio kadang ditolak 403, format
                    # 140 (m4a) biasanya lolos. Coba sekali lagi.
                    if "403" not in str(ex) or args.mode == "thumb":
                        raise
                    print("    [403] coba lagi dengan format 140 (m4a)...")
                    retry_opts = dict(opts, format="140/bestaudio/best")
                    with yt_dlp.YoutubeDL(retry_opts) as y2:
                        y2.download([eu])
                if args.mode != "audio":
                    convert_thumb(args.out, title)
                print("    [ok] selesai")
                done.append({"url": eu, "title": title})
            except Exception as ex:
                print(f"    [GAGAL] {ex}")
                failed.append({"url": eu, "title": title, "error": str(ex)})

    print(f"Selesai: {len(done)} berhasil, {len(skipped)} dilewati "
          f"(sudah ada), {len(failed)} gagal. Folder: {args.out}")
    if args.report:
        with open(args.report, "w", encoding="utf-8") as f:
            json.dump({"done": done, "skipped": skipped, "failed": failed},
                      f, ensure_ascii=False, indent=2)
    return 0 if (done or skipped) else 1


if __name__ == "__main__":
    sys.exit(main())
