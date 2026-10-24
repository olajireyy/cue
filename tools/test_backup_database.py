import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from tools.backup_database import backup_sqlite, backup_postgres, pg_environment


class BackupTests(unittest.TestCase):
    def test_online_snapshot_includes_wal_and_preserves_source(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / 'source.sqlite3'
            connection = sqlite3.connect(source)
            try:
                connection.execute('PRAGMA journal_mode=WAL')
                connection.execute('CREATE TABLE example (value TEXT)')
                connection.execute("INSERT INTO example VALUES ('committed WAL row')")
                connection.commit()
                manifest = backup_sqlite(source, root / 'backup.sqlite3.partial')
                copy = root / manifest['file']
                self.assertEqual(hashlib.sha256(copy.read_bytes()).hexdigest(), manifest['sha256'])
                restored = sqlite3.connect(copy)
                try:
                    self.assertEqual(restored.execute('SELECT value FROM example').fetchone()[0], 'committed WAL row')
                    self.assertEqual(restored.execute('PRAGMA integrity_check').fetchone()[0], 'ok')
                finally:
                    restored.close()
                self.assertEqual(connection.execute('SELECT COUNT(*) FROM example').fetchone()[0], 1)
                self.assertFalse((root / 'backup.sqlite3.partial').exists())
            finally:
                connection.close()

    def test_missing_source_does_not_create_empty_database(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / 'missing.db'
            with self.assertRaises(RuntimeError):
                backup_sqlite(source, Path(temp) / 'backup.partial')
            self.assertFalse(source.exists())

    def test_hosted_missing_credentials_never_falls_back(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict('os.environ', {}, clear=True):
            with self.assertRaisesRegex(RuntimeError, 'Aiven backup pending'):
                backup_postgres(Path(temp) / 'missing', Path(temp) / 'backup.partial')
            self.assertEqual(list(Path(temp).iterdir()), [])

    def test_postgres_credentials_decoded_and_tls_required(self):
        env = pg_environment('postgresql://user:p%40ss@db.example:1234/cue?sslmode=verify-full&sslrootcert=C%3A%2Fca.pem')
        self.assertEqual(env['PGPASSWORD'], 'p@ss')
        self.assertEqual(env['PGSSLMODE'], 'verify-full')
        self.assertEqual(env['PGSSLROOTCERT'], 'C:/ca.pem')
        for uri in ['postgresql://u:secret@host/db?sslmode=disable', 'bad-secret']:
            with self.assertRaises(RuntimeError) as caught:
                pg_environment(uri)
            self.assertNotIn('secret', str(caught.exception))


if __name__ == '__main__':
    unittest.main()
