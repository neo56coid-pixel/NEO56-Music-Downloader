# -*- coding: utf-8 -*-
# =============================================================
#  YouTube Music Downloader v2 — GUI (MP3 / WAV)
#  Perbaikan dari v1: link channel hasil scan tidak ikut terdownload
#  ulang, file yang sudah ada dilewati, 1 link gagal tidak membatalkan
#  seluruh antrian, cek ffmpeg di awal, .part disimpan untuk resume.
#  Fitur: batch link + scan channel + antrian + Stop + limit jumlah
#         + download thumbnail
#  Prasyarat:  pip install yt-dlp   +   ffmpeg di PATH
#  Pakai:      python youtube_music_downloader.py
# =============================================================

import os
import re
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from tkinter.scrolledtext import ScrolledText

try:
    import yt_dlp
    from yt_dlp.utils import DownloadCancelled
except ImportError:
    print("yt-dlp belum terpasang. Jalankan dulu:  pip install yt-dlp")
    sys.exit(1)

DEFAULT_DIR = os.path.join(os.path.expanduser("~"), "Downloads", "Music")
CHANNEL_RE = re.compile(r"youtube\.com/(@|channel/|c/|user/)", re.I)
TAB_RE = re.compile(r"/(videos|shorts|streams|featured|playlists)([/?#].*)?$", re.I)
VIDEO_ID_RE = re.compile(
    r"(?:youtube\.com/(?:watch\?[^#]*v=|shorts/|live/|embed/)|youtu\.be/)"
    r"([A-Za-z0-9_-]{6,})", re.I)


def video_key(url):
    """Kunci dedupe: ID video kalau ketemu, selain itu URL apa adanya."""
    m = VIDEO_ID_RE.search(url or "")
    return "id:" + m.group(1) if m else (url or "").strip()


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("YouTube Music Downloader - MP3 / WAV (Batch + Channel Scanner)")
        self.geometry("800x680")
        self.resizable(False, False)

        self.stat = {"done": 0, "total": 1}
        self.busy = False
        self.scanning = False
        self.stop_flag = threading.Event()
        self.items = {}

        # ---- kotak link multi-baris ----
        top = ttk.LabelFrame(self, text="Link (1 link per baris, enter untuk tambah)")
        top.pack(fill="x", padx=12, pady=(10, 4))
        self.txt = ScrolledText(top, height=4, font=("Consolas", 10),
                                bg="#1e1e1e", fg="#d4d4d4", insertbackground="white")
        self.txt.pack(fill="x", padx=6, pady=6)
        self.txt.bind("<Control-Return>", lambda e: self.start())

        # ---- tombol utama + limit + thumbnail + format ----
        row = ttk.Frame(self)
        row.pack(fill="x", padx=12, pady=4)
        self.btn_dl = ttk.Button(row, text="Download", command=self.start)
        self.btn_dl.pack(side="left")
        self.btn_stop = ttk.Button(row, text="Stop", command=self.stop,
                                   state="disabled")
        self.btn_stop.pack(side="left", padx=(6, 0))
        self.btn_scan = ttk.Button(row, text="Scan Channel", command=self.scan)
        self.btn_scan.pack(side="left", padx=(6, 0))

        ttk.Label(row, text="Max:").pack(side="left", padx=(16, 3))
        self.max_var = tk.StringVar(value="0")
        ttk.Spinbox(row, from_=0, to=9999, width=6, textvariable=self.max_var).pack(side="left")
        ttk.Label(row, text="video").pack(side="left", padx=(2, 0))

        ttk.Label(row, text="Unduh:").pack(side="left", padx=(14, 4))
        self.mode_var = tk.StringVar(value="audio")
        ttk.Radiobutton(row, text="Audio", variable=self.mode_var,
                        value="audio").pack(side="left")
        ttk.Radiobutton(row, text="Thumbnail", variable=self.mode_var,
                        value="thumb").pack(side="left", padx=(4, 0))
        ttk.Radiobutton(row, text="Keduanya", variable=self.mode_var,
                        value="both").pack(side="left", padx=(4, 0))

        ttk.Label(row, text="Format:").pack(side="left", padx=(14, 4))
        self.fmt_var = tk.StringVar(value="mp3")
        ttk.Radiobutton(row, text="MP3", variable=self.fmt_var,
                        value="mp3").pack(side="left")
        ttk.Radiobutton(row, text="WAV", variable=self.fmt_var,
                        value="wav").pack(side="left", padx=(6, 0))

        # ---- folder ----
        frow = ttk.Frame(self)
        frow.pack(fill="x", padx=12, pady=4)
        ttk.Label(frow, text="Folder:").pack(side="left")
        self.dir_var = tk.StringVar(value=DEFAULT_DIR)
        ttk.Entry(frow, textvariable=self.dir_var).pack(
            side="left", fill="x", expand=True, padx=(8, 6))
        ttk.Button(frow, text="Browse...", width=10,
                   command=self.browse).pack(side="left")

        # ---- daftar antrian (tree + checkbox) ----
        mid = ttk.LabelFrame(self, text="Antrian / hasil scan channel (centang yang mau didownload)")
        mid.pack(fill="both", expand=True, padx=12, pady=4)
        wrap = ttk.Frame(mid)
        wrap.pack(fill="both", expand=True, padx=6, pady=6)
        cols = ("chk", "title", "url")
        self.tree = ttk.Treeview(wrap, columns=cols, show="headings", height=8)
        self.tree.heading("chk", text="")
        self.tree.heading("title", text="Judul")
        self.tree.heading("url", text="URL")
        self.tree.column("chk", width=44, anchor="center", stretch=False)
        self.tree.column("title", width=340, anchor="w")
        self.tree.column("url", width=340, anchor="w")
        vsb = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="left", fill="y")
        self.tree.bind("<Button-1>", self.on_tree_click)
        self.tree.tag_configure("odd", background="#f2f2f2")

        brow = ttk.Frame(mid)
        brow.pack(fill="x", padx=6, pady=(0, 6))
        ttk.Button(brow, text="Select All", width=10,
                   command=lambda: self.set_all(True)).pack(side="left")
        ttk.Button(brow, text="Uncheck All", width=12,
                   command=lambda: self.set_all(False)).pack(side="left", padx=(6, 0))
        ttk.Button(brow, text="Hapus Antrian", width=14,
                   command=self.clear_queue).pack(side="left", padx=(6, 0))
        ttk.Label(brow, text="Klik kolom kiri buat centang/hapus centang").pack(
            side="left", padx=(12, 0))

        # ---- progress + log ----
        drow = ttk.Frame(self)
        drow.pack(fill="x", padx=12, pady=6)
        self.pbar = ttk.Progressbar(drow, mode="determinate", maximum=100)
        self.pbar.pack(side="left", fill="x", expand=True)
        self.pct = ttk.Label(drow, text="idle", width=10, anchor="e")
        self.pct.pack(side="left", padx=(8, 0))

        self.logbox = ScrolledText(self, height=9, state="disabled",
                                   font=("Consolas", 9),
                                   bg="#1e1e1e", fg="#d4d4d4")
        self.logbox.pack(fill="both", padx=12, pady=(0, 12))

    # ---------------- helper UI (thread-safe) ----------------
    def ui(self, fn, *a):
        self.after(0, fn, *a)

    def log(self, msg, color=None):
        def _w():
            self.logbox.configure(state="normal")
            if color:
                self.logbox.tag_config(color, foreground=color)
                self.logbox.insert("end", msg + "\n", color)
            else:
                self.logbox.insert("end", msg + "\n")
            self.logbox.see("end")
            self.logbox.configure(state="disabled")
        self.ui(_w)

    def setpct(self, text):
        self.ui(lambda: self.pct.configure(text=text))

    def setbar(self, val):
        self.ui(lambda: setattr(self.pbar, "value", val))

    def set_buttons(self, running):
        state = "disabled" if running else "normal"
        self.ui(lambda: self.btn_dl.configure(state=state))
        self.ui(lambda: self.btn_scan.configure(state=state))
        self.ui(lambda: self.btn_stop.configure(
            state="normal" if running else "disabled"))

    def browse(self):
        d = filedialog.askdirectory(initialdir=self.dir_var.get() or DEFAULT_DIR)
        if d:
            self.dir_var.set(d)

    def get_max(self):
        try:
            n = int(self.max_var.get())
            return n if n > 0 else 0
        except ValueError:
            return 0

    # ---------------- tombol stop ----------------
    def stop(self):
        if not (self.busy or self.scanning):
            return
        self.stop_flag.set()
        self.log("[stop] menghentikan proses...", "yellow")
        self.setpct("stopping...")

    # ---------------- tree / checkbox ----------------
    def add_item(self, url, title):
        for info in self.items.values():
            if info["url"] == url:
                return
        iid = str(len(self.items) + 1)
        self.items[iid] = {"url": url, "title": title or "(tanpa judul)",
                           "checked": True}
        self.tree.insert("", "end", iid=iid, tags=("odd",) if len(self.items) % 2 else (),
                         values=("☑", self.items[iid]["title"], url))

    def on_tree_click(self, event):
        if self.tree.identify("region", event.x, event.y) != "cell":
            return
        if self.tree.identify_column(event.x) != "#1":
            return
        iid = self.tree.identify_row(event.y)
        if not iid or iid not in self.items:
            return
        info = self.items[iid]
        info["checked"] = not info["checked"]
        self.tree.set(iid, "chk", "☑" if info["checked"] else "☐")
        return "break"

    def clear_queue(self):
        for iid in list(self.items):
            if self.tree.exists(iid):
                self.tree.delete(iid)
        self.items.clear()

    def set_all(self, state):
        for iid, info in self.items.items():
            info["checked"] = state
            self.tree.set(iid, "chk", "☑" if state else "☐")

    # ---------------- scan channel ----------------
    def scan(self):
        raw = self.txt.get("1.0", "end")
        lines = [l.strip() for l in raw.splitlines() if l.strip()]
        if not lines:
            messagebox.showwarning("Kosong", "Paste link channel dulu di kotak link.")
            return
        ch = lines[-1]
        if self.scanning or self.busy:
            return
        self.scanning = True
        self.stop_flag.clear()
        self.set_buttons(True)
        self.setpct("scanning...")
        self.log("=" * 60)
        self.log(f"Scan channel: {ch}")
        threading.Thread(target=self.scan_worker,
                         args=(ch, self.get_max()), daemon=True).start()

    def scan_worker(self, url, mx):
        try:
            u = url.split("?")[0].rstrip("/")
            if CHANNEL_RE.search(u) and not TAB_RE.search(u):
                u += "/videos"
            with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True,
                                   "extract_flat": "in_playlist",
                                   "playlistend": mx or 2000}) as y:
                info = y.extract_info(u, download=False)
            if self.stop_flag.is_set():
                self.log("[stop] scan dibatalkan.", "yellow")
                self.setpct("idle")
                return
            entries = [e for e in (info.get("entries") or []) if e]
            if not entries:
                raise RuntimeError("Tidak ada video ditemukan. Cek link channel-nya.")
            trimmed = 0
            if mx and len(entries) > mx:
                trimmed = len(entries) - mx
                entries = entries[:mx]

            def _fill():
                for iid in list(self.items):
                    if self.tree.exists(iid):
                        self.tree.delete(iid)
                self.items.clear()
                for e in entries:
                    link = e.get("url") or e.get("webpage_url")
                    if link and not link.startswith("http"):
                        link = "https://www.youtube.com/watch?v=" + link
                    self.add_item(link, e.get("title"))
                msg = f">> {len(entries)} video ditemukan, semua tercentang."
                if trimmed:
                    msg += f" ({trimmed} dilewati karena limit max)"
                self.log(msg, "green")
            self.ui(_fill)
            self.setpct("scan ok")
        except Exception as e:
            self.log(f"[SCAN GAGAL] {e}", "red")
            self.ui(lambda: messagebox.showerror("Scan Gagal", str(e)))
            self.setpct("idle")
        finally:
            self.scanning = False
            self.set_buttons(False)

    # ---------------- mulai download ----------------
    def start(self):
        if self.busy or self.scanning:
            return
        queue = self.collect_queue()
        if not queue:
            messagebox.showwarning("Kosong", "Tidak ada link / tidak ada yang tercentang.")
            return
        if not shutil.which("ffmpeg"):
            messagebox.showerror(
                "ffmpeg tidak ditemukan",
                "ffmpeg belum terpasang / belum masuk PATH.\n"
                "Convert MP3/WAV dan thumbnail butuh ffmpeg.")
            return
        self.busy = True
        self.stop_flag.clear()
        self.set_buttons(True)
        self.setbar(0)
        self.setpct("0%")
        self.log("=" * 60)
        threading.Thread(target=self.worker,
                         args=(queue, self.fmt_var.get(), self.dir_var.get(),
                               self.mode_var.get(), self.get_max()),
                         daemon=True).start()

    def collect_queue(self):
        q, seen = [], set()
        for info in self.items.values():
            k = video_key(info["url"])
            if info["checked"] and k not in seen:
                q.append((info["url"], info["title"]))
                seen.add(k)
        raw = self.txt.get("1.0", "end")
        for line in raw.splitlines():
            u = line.strip()
            if not u:
                continue
            # Kalau antrian hasil scan sudah ada, link channel/playlist di
            # kotak teks adalah sumber scan-nya. Jangan ikutkan lagi,
            # nanti semua video channel terdownload mengabaikan centang.
            if self.items and (CHANNEL_RE.search(u) or "list=" in u):
                continue
            k = video_key(u)
            if k not in seen:
                q.append((u, None))
                seen.add(k)
        return q

    def worker(self, queue, fmt, outdir, mode, mx):
        try:
            os.makedirs(outdir, exist_ok=True)
            self.log(f"Folder  : {outdir}")
            mode_txt = {"audio": "Audio saja", "thumb": "Thumbnail saja",
                        "both": "Keduanya"}[mode]

            # ekspand antrian (single video / playlist)
            videos = []
            failed = 0
            for url, title in queue:
                if self.stop_flag.is_set():
                    break
                try:
                    with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True,
                                           "extract_flat": True}) as y:
                        info = y.extract_info(url, download=False)
                    if info is None:
                        raise RuntimeError("info kosong")
                except Exception as ex:
                    failed += 1
                    self.log(f"[GAGAL baca link] {url} -> {ex}", "red")
                    continue
                entries = [e for e in (info.get("entries") or [info]) if e]
                if len(entries) > 1:
                    self.log(f"Playlist: {info.get('title') or url} "
                             f"({len(entries)} video)")
                    for e in entries:
                        eu = e.get("webpage_url") or e.get("url") or url
                        if eu and not eu.startswith("http"):
                            eu = "https://www.youtube.com/watch?v=" + eu
                        videos.append((eu, e.get("title") or "(tanpa judul)"))
                elif entries:
                    e = entries[0]
                    videos.append((url, title or e.get("title") or "(tanpa judul)"))

            # limit jumlah video
            if mx and len(videos) > mx:
                self.log(f"Limit max: {mx} video ({len(videos) - mx} dilewati).",
                         "yellow")
                videos = videos[:mx]

            total = len(videos)
            if total == 0:
                self.log("[stop] tidak ada video diproses.", "yellow")
                self.setpct("idle")
                return
            self.log(f"Total antrian: {total} video | Mode: {mode_txt}"
                     + (f" | Format: {fmt.upper()}" if mode != "thumb" else ""))

            pps = []
            if mode != "thumb":                      # audio ikut didownload
                pps.append({
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": fmt,
                    "preferredquality": "320" if fmt == "mp3" else "0",
                })

            opts = {
                "format": "bestaudio/best",
                "outtmpl": os.path.join(outdir, "%(title)s.%(ext)s"),
                "quiet": True,
                "no_warnings": True,
                "noprogress": True,
                "progress_hooks": [self.hook],
                "postprocessors": pps,
            }
            if mode != "audio":                      # thumbnail ikut didownload
                opts["writethumbnail"] = True
                pps.append({"key": "FFmpegThumbnailsConvertor",
                            "format": "jpg"})
            if mode == "thumb":                      # tanpa file audio
                opts["skip_download"] = True

            stopped = False
            with yt_dlp.YoutubeDL(opts) as y:
                for i, (vu, vt) in enumerate(videos, 1):
                    if self.stop_flag.is_set():
                        stopped = True
                        break
                    self.log(f"[{i}/{total}] {vt}")
                    self.stat = {"done": i - 1, "total": total}
                    if self._already_done(outdir, vt, fmt, mode):
                        self.log("    [skip] sudah ada di folder", "yellow")
                        self.setbar(i / total * 100)
                        self.setpct(f"{i}/{total}")
                        continue
                    try:
                        try:
                            y.download([vu])
                        except Exception as ex:
                            if "403" not in str(ex) or mode == "thumb":
                                raise
                            self.log("    [403] coba lagi format 140 (m4a)...",
                                     "yellow")
                            retry_opts = dict(opts, format="140/bestaudio/best")
                            with yt_dlp.YoutubeDL(retry_opts) as y2:
                                y2.download([vu])
                        if mode != "audio":
                            self._convert_thumb(outdir, vt)
                        self.log("    [ok] selesai", "green")
                    except DownloadCancelled:
                        if self.stop_flag.is_set():
                            stopped = True
                            self.log("    [stop] download dibatalkan", "yellow")
                            break
                        failed += 1
                        self.log("    [GAGAL] dibatalkan", "red")
                    except Exception as ex:
                        if self.stop_flag.is_set():
                            stopped = True
                            break
                        failed += 1
                        self.log(f"    [GAGAL] {ex}", "red")
                    self.setbar(i / total * 100)
                    self.setpct(f"{i}/{total}")

            if stopped:
                self.log("    file .part disimpan, download berikutnya "
                         "melanjutkan (resume).", "yellow")
                self.log(f"[stop] dihentikan di item {min(i, total)}/{total}.",
                         "yellow")
                self.setpct("stopped")
            elif failed:
                self.log(f"Selesai dengan {failed} video gagal.", "red")
                self.setpct("done")
            else:
                self.log(f">> Semua selesai ({total} video). File ada di folder tujuan.",
                         "green")
                self.setpct("done")
        except Exception as e:
            self.log(f"[GAGAL] {e}", "red")
            self.ui(lambda: messagebox.showerror("Error", str(e)))
            self.setpct("idle")
        finally:
            self.busy = False
            self.set_buttons(False)

    def _already_done(self, outdir, title, fmt, mode):
        # True kalau semua file hasil untuk judul ini sudah ada & tidak kosong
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

    def _convert_thumb(self, outdir, title):
        # yt-dlp tidak menjalankan postprocessor saat skip_download,
        # jadi thumbnail .webp/.png diubah ke .jpg sendiri pakai ffmpeg
        from yt_dlp.utils import sanitize_filename
        stem = sanitize_filename(title or "").strip() or "video"
        jpg = os.path.join(outdir, stem + ".jpg")
        if os.path.isfile(jpg):
            return
        for ext in (".webp", ".png", ".jpeg"):
            src = os.path.join(outdir, stem + ext)
            if os.path.isfile(src):
                r = subprocess.run(["ffmpeg", "-y", "-v", "error",
                                    "-i", src, jpg])
                if r.returncode == 0 and os.path.isfile(jpg):
                    os.remove(src)
                return

    # ---------------- hook progres per video ----------------
    def hook(self, d):
        if self.stop_flag.is_set():
            raise DownloadCancelled()
        if d["status"] == "downloading":
            t = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            if t:
                item = d["downloaded_bytes"] / t * 100
                done, total = self.stat["done"], self.stat["total"]
                overall = (done + item / 100) / total * 100
                self.setbar(overall)
                self.setpct(f"{overall:.0f}%")
        elif d["status"] == "finished":
            self.setpct("convert...")


if __name__ == "__main__":
    App().mainloop()
