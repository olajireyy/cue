"""Encrypted database snapshots for a Chromium WhatsApp profile."""
import hashlib
import io
import logging
from pathlib import Path
import shutil
import zipfile
import time
from concurrent.futures import ThreadPoolExecutor

from django.db import close_old_connections

from dashboard.credential_crypto import decrypt_bytes, encrypt_bytes
from dashboard.models import WhatsAppSessionBackup

logger = logging.getLogger(__name__)


class BrowserProfileBackup:
    """Throttle every attempt and keep Django ORM off Playwright's loop thread."""
    def __init__(self, interval=600):
        self.interval = interval
        self.next_attempt = 0

    def run_if_due(self, user_id, profile_dir):
        now = time.monotonic()
        if now < self.next_attempt:
            return False
        self.next_attempt = now + self.interval
        with ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(backup_profile, user_id, profile_dir).result()


MAX_FILE_SIZE = 20 * 1024 * 1024
MAX_ARCHIVE_INPUT = 80 * 1024 * 1024
EXCLUDED_PARTS = {
    'cache', 'code cache', 'gpucache', 'dawncache', 'shadercache',
    'grshadercache', 'crashpad', 'browsermetrics', 'optimizationguidepredictionmodels',
}
EXCLUDED_NAMES = {'singletonlock', 'singletoncookie', 'singletonsocket', 'lock', 'lockfile'}


def _profile_files(profile):
    total = 0
    for path in profile.rglob('*'):
        if not path.is_file() or path.is_symlink():
            continue
        relative = path.relative_to(profile)
        lowered = {part.casefold() for part in relative.parts}
        if lowered & EXCLUDED_PARTS or path.name.casefold() in EXCLUDED_NAMES:
            continue
        try:
            size = path.stat().st_size
        except OSError:
            continue
        if size > MAX_FILE_SIZE or total + size > MAX_ARCHIVE_INPUT:
            continue
        total += size
        yield path, relative, size


def backup_profile(user_id, profile_dir):
    profile = Path(profile_dir).resolve()
    if not (profile / 'Default').is_dir():
        return False
    close_old_connections()
    try:
        stream = io.BytesIO()
        total = 0
        with zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            for path, relative, size in _profile_files(profile):
                try:
                    archive.write(path, relative.as_posix())
                    total += size
                except OSError:
                    continue
        payload = stream.getvalue()
        if not payload:
            return False
        digest = hashlib.sha256(payload).hexdigest()
        # Check only the tiny digest, never fetch a potentially 80 MB archive
        # to decide whether to replace it.
        if WhatsAppSessionBackup.objects.filter(user_id=user_id, archive_sha256=digest).exists():
            return True
        WhatsAppSessionBackup.objects.bulk_create([
            WhatsAppSessionBackup(user_id=user_id, encrypted_archive=encrypt_bytes(payload),
                                  archive_sha256=digest, uncompressed_size=total),
        ], update_conflicts=True, unique_fields=['user'],
            update_fields=['encrypted_archive', 'archive_sha256', 'uncompressed_size', 'updated_at'])
        return True
    except Exception:
        logger.warning('WhatsApp session backup failed for user id=%s.', user_id)
        return False
    finally:
        close_old_connections()


def restore_profile(user_id, profile_dir):
    profile = Path(profile_dir).resolve()
    if (profile / 'Default').is_dir():
        return False
    close_old_connections()
    try:
        saved = WhatsAppSessionBackup.objects.filter(user_id=user_id).first()
        if not saved:
            return False
        payload = decrypt_bytes(saved.encrypted_archive)
        if hashlib.sha256(payload).hexdigest() != saved.archive_sha256:
            raise ValueError('WhatsApp session archive checksum mismatch.')
        profile.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(io.BytesIO(payload), 'r') as archive:
            for info in archive.infolist():
                target = (profile / info.filename).resolve()
                if target != profile and profile not in target.parents:
                    raise ValueError('Unsafe WhatsApp session archive path.')
                if info.file_size > MAX_FILE_SIZE:
                    raise ValueError('WhatsApp session archive contains an oversized file.')
            archive.extractall(profile)
        return (profile / 'Default').is_dir()
    except Exception:
        logger.warning('WhatsApp session restore failed for user id=%s; relinking is required.', user_id)
        WhatsAppSessionBackup.objects.filter(user_id=user_id).delete()
        if profile.exists():
            shutil.rmtree(profile, ignore_errors=True)
        return False
    finally:
        close_old_connections()


def delete_backup(user_id):
    WhatsAppSessionBackup.objects.filter(user_id=user_id).delete()
