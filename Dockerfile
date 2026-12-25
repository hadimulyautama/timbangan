# Standalone frontend build; no Node runtime in the production image.
FROM node:22.23.2-bookworm-slim@sha256:43aeff40f4afc22e83f7589a2f37e111cff5ca84529571f1c8415bcc5fcc21b2 AS frontend
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --ignore-scripts --no-audit --no-fund
COPY contracts /contracts
COPY app/timbangan/static/viewport-shell.js app/timbangan/static/viewport-shell.d.ts app/timbangan/static/viewport-shell.css /app/timbangan/static/
COPY frontend ./
RUN npm run types && npm run build

# Satu jalur baca Riwayat memakai Laravel for Rust resmi; Python tetap
# menangani sesi, HTML dan penulis lain. Simpan reguler memakai unit kerja
# Rust atomik yang dinegosiasikan saat readiness; pool tetap dua koneksi.
FROM rust:1.99.0-slim-bookworm@sha256:ba81bc3eaa4422af576c0262515d96b0111a628a6ccc2c86557cf55c9a4bbee0 AS rust-reader
ENV CARGO_BUILD_JOBS=1
WORKDIR /reader
COPY rust-reader ./rust-reader
COPY backend ./backend
WORKDIR /reader/backend
RUN cargo build --release --locked && cargo test --release --locked --lib

# Image Pos Timbang — tanpa bot dan tanpa lapisan AI.
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# tzdata dibutuhkan ZoneInfo (APP_TIMEZONE=Asia/Jakarta).
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt tzdata

# pg_dump/pg_restore untuk memindahkan TeraFlow ke basis datanya sendiri
# (scripts/pindah_basis.py). Dari PGDG karena versinya tak boleh lebih tua
# daripada server Postgres yang disalin. Boleh dibuang sesudah pindah.
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-common ca-certificates \
    && /usr/share/postgresql-common/pgdg/apt.postgresql.org.sh -y \
    && apt-get install -y --no-install-recommends postgresql-client \
    && rm -rf /var/lib/apt/lists/* && pg_dump --version

# Paket bersama (repo core/, di-vendor oleh core/scripts/sinkron.py).
COPY hmu_dokumen ./hmu_dokumen
COPY hmu_core ./hmu_core
COPY hmu_identitas ./hmu_identitas
COPY app ./app
COPY --from=frontend /frontend/dist ./frontend/dist
COPY migrations ./migrations
COPY scripts ./scripts
COPY alembic.ini .
COPY --from=rust-reader /reader/backend/target/release/teraflow-riwayat-reader /app/bin/teraflow-riwayat-reader
COPY docker/entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

# Commit yang di-build ke image ini, supaya Pengaturan bisa menyebutnya
# (app/timbangan/versi.py). Variabel build Railway hanya terlihat bila
# dideklarasikan ARG. Kosong bila build tak dipicu GitHub; saat itu layar
# menulis "commit ?", bukan mengarang.
ARG RAILWAY_GIT_COMMIT_SHA
RUN printf '%s' "${RAILWAY_GIT_COMMIT_SHA}" > /app/KOMIT

# Railway mengganti CMD tetapi TIDAK mengganti ENTRYPOINT — penyelarasan
# skema karenanya selalu berjalan lebih dulu. Bentuk `sh -c` dipakai supaya
# ${PORT} benar-benar ter-ekspansi; Railway menjalankan perintah start
# sebagai argv, bukan lewat shell.
ENTRYPOINT ["/entrypoint.sh"]
# --proxy-headers / --forwarded-allow-ips: Railway menaruh proxy di depan
# aplikasi, dan tanpa keduanya uvicorn membaca sambungan dari proxy itu apa
# adanya. Dua akibatnya, dan dua-duanya diam:
#
#   · `request.url.scheme` terbaca "http" walau pengunjungnya memakai HTTPS,
#     jadi cookie sesi dipasang TANPA bendera Secure — cookie yang boleh
#     ikut berangkat lewat sambungan tak terenkripsi;
#   · `request.client.host` berisi alamat proxy, jadi SELURUH jejak audit
#     menyebut alamat yang sama untuk semua orang, dan "dari mana login itu
#     datang" tak punya jawaban.
#
# `*` aman di sini karena satu-satunya jalan masuk ke container ini adalah
# proxy Railway itu sendiri; port-nya tak terbuka ke jaringan lain.
# Temuan QA T-27.
CMD ["sh", "-c", "uvicorn app.timbangan.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
