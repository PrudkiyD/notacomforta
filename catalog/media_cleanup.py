"""Пошук і видалення фото та прайсів у media, на які ніщо не посилається."""
import html
import json
import logging
import os
import re
import time
import unicodedata
from datetime import date
from urllib.parse import unquote

from django.apps import apps
from django.conf import settings
from django.db import models

logger = logging.getLogger(__name__)

# Перевіряємо фото, що лежать безпосередньо в media, і всі файли в папці прайсів.
# Іконки, слайдер та інші папки не чіпаємо
IMAGE_EXTENSIONS = ('.jpg', '.jpeg', '.png', '.webp', '.gif')
PRICES_FOLDER = 'files'
# Скільки днів файл має бути непотрібним, перш ніж його можна видалити
GRACE_DAYS = 5
# Якщо непотрібною виглядає більша частка файлів, це схоже на збій у базі: нічого не видаляємо
MAX_UNUSED_SHARE = 0.5
# Тут щоденна перевірка запам'ятовує, з якого дня файл не використовується
STATE_FILE = os.path.join(settings.BASE_DIR, 'unused_media.json')

MEDIA_LINK = re.compile(r'media/([^"\'<>\r\n]+)')


def normalize(path):
    name = os.path.basename(path.replace('\\', '/').rstrip('/'))
    return unicodedata.normalize('NFC', name)


def get_used_names():
    """Імена всіх файлів, які згадуються в базі, шаблонах і статиці."""
    used = set()

    def add(value):
        for variant in (value, unquote(value), html.unescape(value), unquote(html.unescape(value))):
            used.add(normalize(variant))
            used.add(normalize(variant.split('?')[0]))

    for model in apps.get_models():
        for field in model._meta.concrete_fields:
            if field.is_relation:
                continue

            is_file = isinstance(field, models.FileField)

            for value in model._default_manager.values_list(field.name, flat=True).iterator():
                if not value or not (is_file or isinstance(value, str)):
                    continue

                value = str(value)
                if is_file or field.name in ('img', 'image'):
                    add(value)
                for link in MEDIA_LINK.findall(value):
                    add(link)

    for folder in ('templates', 'static'):
        for path, _, names in os.walk(os.path.join(settings.BASE_DIR, folder)):
            for name in names:
                if name.endswith(('.html', '.js', '.css')):
                    with open(os.path.join(path, name), encoding='utf-8', errors='ignore') as f:
                        for link in MEDIA_LINK.findall(f.read()):
                            add(link.split(')')[0])

    return used


def get_files():
    """Файли, які можна перевіряти: пари (шлях відносно media, запис файлу)."""
    with os.scandir(settings.MEDIA_ROOT) as entries:
        for entry in entries:
            if entry.is_file(follow_symlinks=False) and entry.name.lower().endswith(IMAGE_EXTENSIONS):
                yield entry.name, entry

    prices_path = os.path.join(settings.MEDIA_ROOT, PRICES_FOLDER)
    if os.path.isdir(prices_path):
        with os.scandir(prices_path) as entries:
            for entry in entries:
                if entry.is_file(follow_symlinks=False):
                    yield f'{PRICES_FOLDER}/{entry.name}', entry


def find_unused():
    """Повертає {шлях: розмір} непотрібних файлів та загальну кількість перевірених."""
    used = get_used_names()
    unused = {}
    total = 0

    for path, entry in get_files():
        total += 1
        stat = entry.stat()
        is_new = time.time() - stat.st_mtime < 24 * 60 * 60

        if not is_new and normalize(entry.name) not in used:
            unused[path] = stat.st_size

    return unused, total


def load_state():
    try:
        with open(STATE_FILE, encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return {}
    except ValueError:
        logger.warning('Файл %s пошкоджено, відлік днів починається заново', STATE_FILE)
        return {}


def save_state(state):
    temp_file = STATE_FILE + '.tmp'
    with open(temp_file, 'w', encoding='utf-8') as f:
        json.dump(state, f)
    os.replace(temp_file, STATE_FILE)


def to_mb(size):
    return round(size / 1024 / 1024, 1)


def check_unused():
    """Рахує непотрібні файли й запам'ятовує, з якого дня вони не використовуються."""
    unused, total = find_unused()
    old_state = load_state()
    today = date.today().isoformat()

    # Файли, які знову використовуються, зі списку зникають, і відлік для них скидається
    save_state({name: old_state.get(name, today) for name in unused})

    result = {'total': total, 'unused': len(unused), 'unused_mb': to_mb(sum(unused.values()))}
    logger.info('Перевірка media: усього файлів %s, не використовується %s (%s МБ), з них прайсів %s',
                result['total'], result['unused'], result['unused_mb'],
                sum(name.startswith(PRICES_FOLDER + '/') for name in unused))
    return result


def delete_unused():
    """Видаляє файли, які не використовуються щонайменше GRACE_DAYS днів."""
    unused, total = find_unused()
    state = load_state()
    today = date.today()

    if total and len(unused) / total > MAX_UNUSED_SHARE:
        logger.error('Чистку media скасовано: не використовується %s з %s файлів, це схоже на збій у базі',
                     len(unused), total)
        return {'deleted': 0, 'deleted_mb': 0, 'cancelled': True}

    deleted = 0
    deleted_size = 0

    for name, size in unused.items():
        first_seen = state.get(name)
        if not first_seen or (today - date.fromisoformat(first_seen)).days < GRACE_DAYS:
            continue

        try:
            os.remove(os.path.join(settings.MEDIA_ROOT, name))
        except OSError:
            logger.exception('Не вдалося видалити файл: %r', name)
            continue

        deleted += 1
        deleted_size += size
        state.pop(name)
        logger.info('Видалено непотрібний файл: %r', name)

    save_state(state)

    result = {'deleted': deleted, 'deleted_mb': to_mb(deleted_size), 'cancelled': False}
    logger.info('Чистка media: видалено файлів %s (%s МБ), ще очікують %s',
                deleted, result['deleted_mb'], len(unused) - deleted)
    return result
