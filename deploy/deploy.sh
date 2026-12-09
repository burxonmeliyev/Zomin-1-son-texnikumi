#!/usr/bin/env bash
# Serverda yangilash/ilk o'rnatish:  cd /srv/texnikum && bash deploy/deploy.sh
set -euo pipefail
cd "$(dirname "$0")/.."

[ -f .env ] || { echo "XATO: .env yo'q. deploy/env.production.example dan nusxa oling."; exit 1; }
grep -q '^DJANGO_DEBUG=0' .env || { echo "XATO: .env da DJANGO_DEBUG=0 bo'lishi shart."; exit 1; }

[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install --upgrade pip -q
.venv/bin/pip install -r requirements.txt -q

[ -f db.sqlite3 ] && bash deploy/backup.sh || true     # migratsiyadan oldin zaxira

.venv/bin/python manage.py migrate --noinput
.venv/bin/python manage.py collectstatic --noinput
.venv/bin/python manage.py tarjima_kompilyatsiya || true
.venv/bin/python manage.py check --deploy

chmod 600 .env .secret_key db.sqlite3 2>/dev/null || true
chmod 750 logs 2>/dev/null || true

if command -v systemctl >/dev/null && systemctl is-active --quiet texnikum; then
    sudo systemctl restart texnikum
    echo "Xizmat qayta ishga tushirildi."
fi

# Telegram bot (ixtiyoriy): token bo'lsa webhook holatini ko'rsatadi
if grep -qE '^TELEGRAM_BOT_TOKEN=.+' .env; then
    echo "--- Telegram webhook holati ---"
    .venv/bin/python manage.py telegram_webhook holat || echo "OGOHLANTIRISH: webhook holatini olib bo'lmadi (token/tarmoqni tekshiring)."
    echo "(Birinchi marta yoki manzil o'zgargan bo'lsa:  .venv/bin/python manage.py telegram_webhook o'rnat)"
fi
echo "Tayyor."
