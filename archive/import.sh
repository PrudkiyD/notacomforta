#!/bin/bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
BACKUP_DIR="${PROJECT_DIR}/archive/backup_data"

set -a
source "${PROJECT_DIR}/.env"
set +a

CONTAINER=$(docker compose -f "${PROJECT_DIR}/docker/prod/docker-compose.yml" ps -q db 2>/dev/null || true)
if [ -z "$CONTAINER" ]; then
    CONTAINER=$(docker ps --filter "name=db" --format "{{.Names}}" | head -n1)
fi

if [ -z "$CONTAINER" ]; then
    echo "Не вдалося знайти контейнер бази даних. Вкажи його вручну."
    exit 1
fi

if [ $# -eq 0 ]; then
    echo "Використання: ./import.sh <назва_бекапу>"
    echo ""
    echo "Доступні бекапи:"
    ls -1t "$BACKUP_DIR"
    exit 1
fi

BACKUP_FILE="$1"
FULL_PATH="${BACKUP_DIR}/$(basename "$BACKUP_FILE")"

if [ ! -f "$FULL_PATH" ]; then
    echo "Файл не знайдено: $FULL_PATH"
    exit 1
fi

echo "Відновлюю ${POSTGRES_DB} з $FULL_PATH (контейнер: $CONTAINER)"
read -rp "Це перезапише поточні дані. Продовжити? (y/N): " CONFIRM
[[ "$CONFIRM" =~ ^[Yy]$ ]] || { echo "Скасовано."; exit 0; }

CONTAINER_TMP="/tmp/$(basename "$FULL_PATH")"
docker cp "$FULL_PATH" "$CONTAINER:$CONTAINER_TMP"
docker exec -t "$CONTAINER" pg_restore -v -U "${POSTGRES_USER}" -d "${POSTGRES_DB}" --clean --if-exists "$CONTAINER_TMP"
docker exec "$CONTAINER" rm "$CONTAINER_TMP"
echo "Відновлення завершено успішно."
