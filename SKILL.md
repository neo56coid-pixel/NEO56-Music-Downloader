# YouTube Music Downloader

## Alatnya

- Pakai CLI headless `~/workspace/custom-skills/youtube_music_downloader/scripts/yt_music_cli.py` untuk pekerjaan Muse di mesin ini.

- Serahkan GUI `~/workspace/custom-skills/youtube_music_downloader/scripts/youtube_music_downloader_gui.py` hanya saat pengguna mau menjalankan tools ini sendiri di PC-nya, karena GUI Tkinter butuh layar.

- Cek dulu yt-dlp tersedia dengan `python3 -c "import yt_dlp"` dan ffmpeg tersedia dengan `ffmpeg -version` sebelum download.

- Pakai python dari venv yang sudah ada bila python sistem tidak punya yt_dlp, dan pasang yt-dlp ke venv hanya bila tidak ada venv yang bisa dipakai.

## Cara menjalankan

- Jalankan scan dulu untuk link channel atau playlist dengan `--scan --max <jumlah>` lalu tunjukkan daftar bernomornya ke pengguna sebelum download banyak video.

- Download video pilihan dari satu channel atau playlist dengan `--select 1,3,5-8` dan batasi jumlahnya dengan `--max <jumlah>` bila pengguna menyebut batas.

- Pakai default `--format mp3` dan `--mode audio` kecuali pengguna minta WAV, thumbnail saja dengan `--mode thumb`, atau keduanya dengan `--mode both`.

- Arahkan `--out` ke folder proyek yang sedang dikerjakan atau folder yang pengguna sebut, dan jangan biarkan hasil penting hanya tinggal di folder sementara.

- Tambahkan `--report <file.json>` untuk batch lebih dari satu video supaya hitungan berhasil, dilewati, dan gagal punya catatan yang bisa dicek ulang.

- Biarkan perilaku skip apa adanya karena file yang sudah ada di folder tujuan memang dilewati, dan hapus file lama hanya atas perintah pengguna bila ia mau download ulang.

## Memeriksa hasil

- Verifikasi file hasil di folder tujuan dengan ukuran file dan durasi ffprobe untuk audio, bukan hanya dari tulisan selesai di log.

- Laporkan hitungan jujur berisi berapa berhasil, berapa dilewati karena sudah ada, dan berapa gagal beserta judul yang gagal.

- Perlakukan peringatan soal JavaScript runtime dari yt-dlp sebagai tanda sebagian format bisa hilang, dan sebutkan itu bila kualitas audio hasil terasa di bawah harapan.

- Berhenti mengulang percobaan bila YouTube memberi bot check atau penolakan akses, laporkan apa adanya ke pengguna, dan tawarkan jalur browser hanya sebagai pilihan berikutnya.

## Batasan yang sudah terbukti

- Ingat bahwa thumbnail hasil yt-dlp bisa berbentuk webp dan script mengubahnya sendiri ke jpg memakai ffmpeg karena postprocessor yt-dlp tidak jalan saat download dilewati.

- Ingat bahwa MP3 320 kbps adalah hasil convert dan tidak menaikkan kualitas sumber yang aslinya lebih rendah.

- Uji pada Desember 2026 membuktikan scan channel, download thumbnail jpg, skip file yang sudah ada, dan download MP3 berjalan, sedangkan tampilan GUI perlu diuji visual di PC pengguna.

- Ingat bahwa format opus bestaudio bisa ditolak YouTube dengan 403 untuk video tertentu dan kedua script otomatis mencoba sekali lagi dengan format 140 m4a, terbukti pada video berdurasi 1 jam 30 menit 54 detik pada Desember 2026.

- Periksa ruang kuota workspace sebelum download file besar karena kuota bisa habis walau df masih menunjukkan ruang kosong, dan file hasil besar bisa tertahan di ruang cadangan sementara yang tidak permanen.

## Available connectors

- Use `muse.connector_search` to find other connectors and `muse.skill_search` to find related skills.

- If nothing here fits, look on the web for a maintained API or MCP server and set it up with [Custom Connectors and MCPs](/opt/muse/skills/custom-connector-setup/SKILL.md), or build a custom connector.
