#!/bin/bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
BACKUP_DIR="${PROJECT_DIR}/archive/backup_data"
mkdir -p "$BACKUP_DIR"

# Підтягуємо змінні з .env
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

TIMESTAMP=$(date +"%Y-%m-%d_%H-%M-%S")
BACKUP_FILE="${BACKUP_DIR}/backup_${TIMESTAMP}.dump"

echo "Контейнер: $CONTAINER | База: ${POSTGRES_DB}"
docker exec -t "$CONTAINER" pg_dump -U "${POSTGRES_USER}" -d "${POSTGRES_DB}" -F c -f "/tmp/backup_${TIMESTAMP}.dump"
docker cp "$CONTAINER:/tmp/backup_${TIMESTAMP}.dump" "$BACKUP_FILE"
docker exec "$CONTAINER" rm "/tmp/backup_${TIMESTAMP}.dump"

echo "Готово: $BACKUP_FILE"

# Видаляємо бекапи, старші за 30 днів (лише якщо новий бекап створено і він не порожній)
if [ -s "$BACKUP_FILE" ]; then
    echo "Видаляємо бекапи, старші за 30 днів:"
    find "$BACKUP_DIR" -maxdepth 1 -type f -name "backup_*.dump" -mtime +30 -print -delete
else
    echo "Новий бекап порожній, старі не видаляємо."
    exit 1
fi
