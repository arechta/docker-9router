# 9router di rootless Podman: panduan

> [Indeks](./README.md) · [English](./README.en-US.md)

Path dan id di bawah ini milik host asalnya: folder `/opt/deploy/arechta.dev/container/9router`, user layanan `deploy-arechta` (uid 960).
Untuk host lain, ubah di `quadlet/`, `host/`, dan `scripts/build-image.sh`.

Semua perintah memakai fungsi ini:

```bash
svc() { sudo -u deploy-arechta env -C / XDG_RUNTIME_DIR=/run/user/960 "$@"; }
```

## Pemakaian harian

| Keperluan | Perintah |
| --- | --- |
| Status | `svc systemctl --user status 9router` |
| Log | `journalctl CONTAINER_NAME=9router -f` |
| Stop, start, restart | `svc systemctl --user stop 9router` (atau `start`, `restart`) |
| Tambah platform dan key-nya | `python3 scripts/add-provider.py` |
| Hubungkan Cursor lewat browser | `python3 scripts/cursor-login.py` |

9router mendengarkan di `127.0.0.1:9090`; akses dari tempat lain lewat reverse proxy. Pemanggil selalu butuh API key, juga dari host ini.

## Pengaturan dan secret

- Pengaturan: edit `quadlet/9router.env` (penjelasan di `9router.env.example`), lalu restart. Tidak perlu build, misalnya saat Cursor
  meminta versi klien yang lebih baru.
- Secret disimpan sebagai Podman secret: `9router-jwt-secret`, `9router-initial-password` (password dashboard), `9router-api-key-secret`,
  `9router-machine-id-salt`. Perubahan berlaku setelah restart.

```bash
openssl rand -hex 32 | tr -d '\n' | svc podman secret create --replace 9router-jwt-secret -
svc podman secret inspect --showsecret 9router-initial-password   # menampilkan password di layar
```

Jangan ubah `9router-api-key-secret` atau `9router-machine-id-salt` pada instalasi yang sudah dipakai: API key yang ada bergantung padanya.

## Update dan rollback

1. Di sebuah clone: isi versi dan commit baru di `scripts/sync-repository.sh`, hapus patch yang sudah masuk upstream.
2. `bash scripts/sync-repository.sh && bash scripts/make-locks.sh`, lalu baca diff lockfile. Paket yang berumur di bawah 14 hari ditolak.
3. Bawa commit itu ke folder di host, jalankan `svc bash <folder>/scripts/sync-repository.sh`.
4. Build dengan tag baru (perintah lengkap ada di awal `scripts/build-image.sh`).
5. Tulis tag itu di `quadlet/9router.container`, lalu `svc systemctl --user daemon-reload` dan restart.

Rollback: kembalikan tag lama, lalu restart. Tetap pakai `data/` yang sekarang: login terus diperbarui, salinan lama mungkin harus login ulang.
Jangan pernah menjalankan dua salinan dari `data/` yang sama.

## Cara isolasinya

| Dinding | Letak |
| --- | --- |
| User layanan tidak ada di dalam kontainer (rentang id sendiri) | `UIDMap=`, `/etc/subuid` |
| Tanpa capability, root read-only, system call dikurangi | `9router.container`, `seccomp.json` |
| LAN, VPN, dan host tidak terjangkau, internet tetap terbuka | rute blackhole di `9router.network` |
| Hal yang sama sekali lagi, dari luar kontainer | `host/50-egress.conf` |
| Tanpa skrip install, tanpa jaringan saat kode paket berjalan di build | `build/Containerfile` |

Karena itu provider di LAN atau VPN tidak bisa dipakai tanpa mengubah kedua dinding jaringan. Jaringan Podman tidak berubah di tempat:
stop 9router, `svc podman network rm 9router`, start.

Dinding ini tidak melindungi key milik 9router dari 9router sendiri. Pakai key yang punya batas biaya.

## Host baru

1. Rentang id untuk user, belum dipakai siapa pun: `usermod --add-subuids 1879048192-1880096767 --add-subgids 1879048192-1880096767 <user>`.
2. Salin `host/50-egress.conf` ke `/etc/systemd/system/user@<uid>.service.d/`, `systemctl daemon-reload`, `loginctl enable-linger <user>`.
3. Clone repositori ini sebagai root; `build/repository/` milik user itu, `data/` (mode 0700) milik uid 1879049192.
4. Buat `quadlet/9router.env` dan keempat secret, ambil source, build image.
5. Buat link `/etc/containers/systemd/users/<uid>/9router` ke `quadlet/`, reload, start.

## Masalah

| Tanda | Periksa |
| --- | --- |
| Unit tidak ada setelah reload | `svc /usr/lib/podman/quadlet -dryrun -user`: satu kunci yang tidak dikenal membuang seluruh unit |
| Start butuh beberapa menit | Normal sekali per image baru: Podman menulis ulang pemilik setiap file |
| "Missing mocked response for URL" saat build | Font dashboard baru: `node build/fetch-fonts.mjs <url>` |
| `status=125` atau "Failed" untuk 9router saat shutdown | Tidak berbahaya: Podman tidak bisa membongkar jaringannya saat semua berhenti; 9router sendiri sudah selesai dengan kode 0 |
| `better-sqlite3 unavailable` di log | Memang begitu: SQLite bawaan Node yang dipakai |
