"""Dated, non-destructive local/hosted database backups (no Django startup)."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
from urllib.parse import parse_qs, unquote, urlsplit
import uuid

ROOT = Path(__file__).resolve().parents[1]


def postgres_tools():
    folder = os.environ.get('CUE_PG_BIN')
    candidates = [Path(folder)] if folder else []
    found = shutil.which('pg_dump')
    if found:
        candidates.append(Path(found).parent)
    base = Path(os.environ.get('ProgramFiles', 'C:/Program Files')) / 'PostgreSQL'
    if base.exists():
        candidates.extend(sorted(base.glob('*/bin'), reverse=True))
    suffix = '.exe' if os.name == 'nt' else ''
    for path in candidates:
        if all((path / (name + suffix)).is_file() for name in ('pg_dump', 'pg_restore')):
            return [str(path / (name + suffix)) for name in ('pg_dump', 'pg_restore')]
    raise RuntimeError('Install PostgreSQL client tools matching or newer than the server, or set CUE_PG_BIN.')


def pg_environment(url):
    try:
        parsed = urlsplit(url)
        if parsed.scheme not in ('postgres', 'postgresql') or not parsed.hostname or not parsed.path.strip('/'):
            raise ValueError()
        query = parse_qs(parsed.query)
        mode = query.get('sslmode', ['require'])[0]
        if mode not in ('require', 'verify-ca', 'verify-full'):
            raise ValueError()
        env = {k: v for k, v in os.environ.items() if not k.startswith('PG')}
        env.update(PGHOST=parsed.hostname, PGPORT=str(parsed.port or 5432),
                   PGDATABASE=unquote(parsed.path.lstrip('/')), PGUSER=unquote(parsed.username or ''),
                   PGPASSWORD=unquote(parsed.password or ''), PGSSLMODE=mode, PGCONNECT_TIMEOUT='15')
        for param, name in [('sslrootcert', 'PGSSLROOTCERT'), ('sslcert', 'PGSSLCERT'), ('sslkey', 'PGSSLKEY')]:
            if param in query:
                env[name] = query[param][0]
        return env
    except (ValueError, TypeError):
        raise RuntimeError('Invalid PostgreSQL URI; use a database name and sslmode=require or stronger.') from None


def finish(path, kind, verification):
    final = path.with_suffix('')  # remove .partial only after validation
    path.rename(final)
    with final.open('rb') as handle:
        digest = hashlib.file_digest(handle, 'sha256').hexdigest()
    manifest = {'created_utc': datetime.now(timezone.utc).isoformat(), 'kind': kind,
                'file': final.name, 'bytes': final.stat().st_size, 'sha256': digest,
                'verification': verification, 'application_restore_tested': False}
    final.with_suffix(final.suffix + '.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    return manifest


def backup_sqlite(source, destination):
    if not source.is_file():
        raise RuntimeError('Local SQLite source does not exist; no empty database was created.')
    # SQLite online backup includes committed WAL state while the application is running.
    with closing(sqlite3.connect(source.resolve().as_uri() + '?mode=ro', uri=True)) as src:
        with closing(sqlite3.connect(destination)) as dst:
            src.backup(dst, pages=256)
            if dst.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
                raise RuntimeError('SQLite backup integrity check failed.')
    return finish(destination, 'local-sqlite', 'SQLite online backup and PRAGMA integrity_check passed')


def backup_postgres(url_file, destination):
    url = url_file.read_text(encoding='utf-8-sig').strip() if url_file.is_file() else ''
    url = url or os.environ.get('CUE_DATABASE_URL') or os.environ.get('DATABASE_URL')
    if not url:
        raise RuntimeError('Aiven backup pending: supply .cue-secrets/aiven-database-url.txt or CUE_DATABASE_URL.')
    env = pg_environment(url)
    dump, restore = postgres_tools()
    # Password/URI never enters the process command line, logs, or manifest.
    result = subprocess.run([dump, '--format=custom', '--no-password', '--lock-wait-timeout=30000', '--file', str(destination)],
                            env=env, capture_output=True, timeout=1800)
    if result.returncode:
        raise RuntimeError('pg_dump failed; check connection, credentials, network, disk space and client/server versions. Private stderr suppressed.')
    result = subprocess.run([restore, '--list', str(destination)], capture_output=True, timeout=120)
    if result.returncode or not destination.stat().st_size:
        raise RuntimeError('PostgreSQL archive listing check failed.')
    result = subprocess.run([restore, '--file', os.devnull, str(destination)], capture_output=True, timeout=1800)
    if result.returncode:
        raise RuntimeError('PostgreSQL archive content extraction check failed.')
    return finish(destination, 'hosted-postgresql', 'pg_dump, archive listing and full SQL extraction passed (not a restore drill)')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kind', choices=['local', 'aiven', 'all'], default='all')
    parser.add_argument('--output', type=Path, default=ROOT / '.cue-backups' / 'database')
    parser.add_argument('--sqlite', type=Path, default=Path(os.environ.get('CUE_DATA_DIR', ROOT)) / 'cue.db')
    parser.add_argument('--url-file', type=Path, default=ROOT / '.cue-secrets' / 'aiven-database-url.txt')
    args = parser.parse_args(argv)
    args.output.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + uuid.uuid4().hex[:8]
    results = []
    for kind in (['local', 'aiven'] if args.kind == 'all' else [args.kind]):
        path = args.output / f'{kind}-{stamp}.{"sqlite3" if kind == "local" else "dump"}.partial'
        try:
            manifest = backup_sqlite(args.sqlite, path) if kind == 'local' else backup_postgres(args.url_file, path)
            results.append({'kind': kind, 'ok': True, 'file': manifest['file']})
        except (RuntimeError, OSError, sqlite3.Error, subprocess.TimeoutExpired) as exc:
            # Unexpected OS/database errors may embed sensitive values; don't print them.
            message = str(exc) if type(exc) is RuntimeError else 'Backup failed; inspect local permissions, disk, database availability or timeout.'
            results.append({'kind': kind, 'ok': False, 'error': message})
    status = {'run_utc': datetime.now(timezone.utc).isoformat(), 'results': results}
    status_path = args.output / f'run-{stamp}.json'
    status_path.write_text(json.dumps(status, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(status, indent=2))
    return 0 if all(item['ok'] for item in results) else 1


if __name__ == '__main__':
    sys.exit(main())
