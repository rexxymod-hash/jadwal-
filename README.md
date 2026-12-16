# Bot Jadwal Olahraga Zen TV 🏆

Bot Telegram yang posting jadwal pertandingan otomatis ke channel lu: bola, basket,
tinju/MMA, MotoGP/F1, badminton, voli. Lengkap sama info **tayang di channel mana**.
Jalannya di GitHub Actions, jadi **gratis dan ga butuh VPS**.

- Tiap jam **07.00 WIB**: posting jadwal hari ini
- Tiap **30 menit**: pengingat pertandingan yang mau mulai + skor akhir yang baru selesai
- Data dari TheSportsDB (gratis). Kalo lu punya API key API-Football, data bolanya
  otomatis pake itu biar lebih lengkap.

---

## Langkah 1 — Bikin bot di @BotFather

1. Buka Telegram, cari **@BotFather**, chat `/newbot`
2. Kasih nama, misal `Jadwal Olahraga Zen TV`
3. Kasih username yang diakhiri `bot`, misal `zentvjadwal_bot`
4. BotFather ngasih **token**. Simpen baik-baik, **jangan disebar, jangan dikirim ke chat siapa pun**.
   Token itu nanti cuma dimasukin ke GitHub Secrets (Langkah 4).

## Langkah 2 — Bikin channel + jadiin bot admin

1. Di Telegram bikin channel baru, misal **Jadwal Olahraga Zen TV** (publik atau privat, bebas)
2. Buka pengaturan channel → **Administrators** → **Add Administrator** → cari username bot lu → tambahin
3. Kasih izin **Post Messages**. Tanpa jadi admin, bot ga bisa posting apa-apa.

### Cara cari ID channel

- Channel **publik**: ID-nya cukup username-nya, contoh `@zentvjadwal`
- Channel **privat**: ID-nya angka kayak `-1001234567890`. Cara dapetnya: forward satu pesan
  dari channel lu ke bot **@userinfobot** atau **@getidsbot**, nanti ID channel-nya muncul.
  Atau buka `https://api.telegram.org/bot<TOKEN>/getUpdates` setelah bot posting sesuatu.

## Langkah 3 — Bikin repo GitHub + upload file

1. Bikin akun di github.com kalo belum punya
2. Klik **New repository**, kasih nama misal `zen-tv-bot-jadwal`.
   Boleh **Public** (menit Actions gratis lebih lega) atau Private, dua-duanya jalan.
   Token lu aman karena disimpen di Secrets, bukan di file.
3. Upload semua isi paket ini ke repo: `bot.py`, `config.json`, `README.md`,
   dan folder `.github/workflows/jadwal.yml`.
   Di web GitHub: **Add file → Upload files**, terus drag semua file-nya.
   Buat file workflow, pastiin jalurnya bener: `.github/workflows/jadwal.yml`.

## Langkah 4 — Isi Secrets

Di repo lu: **Settings → Secrets and variables → Actions → New repository secret**.
Isi ini satu-satu:

| Nama secret | Isi | Wajib? |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` | Token dari BotFather | ✅ Wajib |
| `TELEGRAM_CHANNEL_ID` | `@usernamechannel` atau `-100xxxxxxxxxx` | ✅ Wajib |
| `THESPORTSDB_API_KEY` | Key TheSportsDB lu sendiri kalo punya | Opsional, kosongin aja pake key gratis publik |
| `API_FOOTBALL_KEY` | Key dari api-sports.io buat data bola lebih lengkap | Opsional |

## Langkah 5 — Nyalain Actions + tes manual

1. Buka tab **Actions** di repo, kalo ada tombol buat ngaktifin workflow, klik aktifin.
2. Pilih workflow **Jadwal Olahraga Zen TV** → **Run workflow** → mode `daily` → **Run**.
3. Tunggu bentar, cek channel Telegram lu. Kalo jadwal hari ini nongol, berarti beres! 🎉
4. Kalo gagal, klik run-nya di tab Actions buat liat log errornya. Biasanya sih
   token salah, ID channel salah, atau bot belum jadi admin channel.

Habis itu biarin aja, dia jalan sendiri tiap hari.

---

## Cara ubah liga, olahraga, dan channel tayang

Semua ada di **`config.json`**, tinggal edit di GitHub (klik file-nya → ikon pensil):

- **Olahraga + liga**: di bagian `sports`. Tambah/hapus nama liga di daftar `leagues`.
  Nama liga harus mirip sama nama di TheSportsDB, misal `English Premier League`,
  `Indonesian Super League`, `NBA`, `UFC`, `MotoGP`.
- **Channel tayang**: di bagian `channel_map`, formatnya `"Nama Liga": "Channel / Platform"`.
  Contoh: `"English Premier League": "Vidio / Champions TV"`.
  Liga yang ga ada di pemetaan bakal tampil `📺 Cek Zen TV` (bisa diganti di `channel_fallback`,
  atau kosongin `""` kalo baris channel-nya mau disembunyiin).
- **Tulisan bawah postingan**: ubah `footer`.

> ⚠️ **Penting soal hak siar:** pemetaan channel di `config.json` itu contoh awal aja.
> Hak siar bisa pindah tangan tiap musim, jadi **cek dan ubah sendiri** sesuai info resmi
> terbaru sebelum channel lu rame. Jangan sampe follower lu salah info.

## Cara ubah jam posting

Edit `.github/workflows/jadwal.yml`, bagian `cron`. Inget, jam cron itu **UTC**,
WIB = UTC+7. Contoh:

- `0 0 * * *` = 07.00 WIB (jadwal harian)
- `30 23 * * *` = 06.30 WIB
- `*/30 * * * *` = tiap 30 menit (pengingat + hasil)

## Catatan jujur

- **Jadwal GitHub Actions bisa telat beberapa menit** dari jam yang diset, itu normal.
  Buat pengingat kick-off masih aman karena bot ngecek jendela 20–50 menit sebelum mulai.
- Bot ini **ga bisa balas chat langsung** (misal perintah `/jadwal`), karena dia cuma
  bangun pas jadwal posting terus tidur lagi. Kalo nanti mau bot yang bisa diajak chat,
  itu butuh server/VPS yang hidup 24 jam.
- **Anti dobel posting:** bot ini ga nyimpen database, jadi pengingat/hasil diatur pake
  jendela waktu (pengingat cuma buat yang mulai 20–50 menit lagi, hasil cuma buat yang
  selesai di jendela waktunya). Selama Actions jalan normal tiap 30 menit, dobel hampir
  ga kejadian. Tapi kalo lu jalanin manual berkali-kali atau jadwalnya telat parah,
  postingan yang sama bisa nongol dua kali. Maklum ya Bos.
- Data TheSportsDB gratis kadang kurang lengkap buat liga kecil, dan skor akhir bisa
  telat masuk. Kalo mau bola yang paling akurat, isi `API_FOOTBALL_KEY`.
- Kalo repo ga ada aktivitas sama sekali selama 60 hari, GitHub bisa matiin jadwal
  otomatisnya. Tinggal nyalain lagi di tab Actions.

## Tes di komputer sendiri (opsional)

```bash
python bot.py --mode daily --dry-run     # cetak jadwal hari ini, ga dikirim
python bot.py --mode reminder --dry-run  # cetak pengingat
python bot.py --mode daily --dry-run --sample  # tes format pake data contoh
```

Gas Bos, semoga channel-nya rame! 📺⚽
- Key gratis TheSportsDB membatasi jumlah event per panggilan (terlihat saat tes:
  maksimal 3 event per olahraga per hari), jadi jadwal bisa tidak lengkap.
  Buat data lebih lengkap: isi `API_FOOTBALL_KEY` buat bola, atau upgrade
  TheSportsDB premium dan isi `THESPORTSDB_API_KEY`.
