#!/usr/bin/env bash
# Baza + yuklangan fayllar zaxirasi (7 kunlik aylanma). Cron: 0 3 * * * /srv/texnikum/deploy/backup.sh
# Zaxirani serverdan TASHQARIDA ham saqlang (boshqa kompyuter / bulut) — server buzilsa, ular yo'qolmasin.
set -euo pipefail
cd "$(dirname "$0")/.."
KATALOG="${BACKUP_DIR:-/var/backups/texnikum}"
SANA="$(date +%Y%m%d-%H%M%S)"
mkdir -p "$KATALOG"; chmod 700 "$KATALOG"

DB="${DJANGO_DB_PATH:-db.sqlite3}"
if [ -f "$DB" ]; then
    # .backup — baza ishlab turganda ham izchil nusxa beradi (oddiy cp emas)
    python3 - "$DB" "$KATALOG/db-$SANA.sqlite3" <<'PY'
import sqlite3, sys
src, dst = sqlite3.connect(sys.argv[1]), sqlite3.connect(sys.argv[2])
src.backup(dst); dst.close(); src.close()
PY
fi
[ -d media ] && tar -czf "$KATALOG/media-$SANA.tar.gz" media
chmod 600 "$KATALOG"/*-"$SANA"* 2>/dev/null || true
find "$KATALOG" -type f -mtime +7 -delete
echo "Zaxira: $KATALOG ($SANA)"
