import sqlite3
from datetime import datetime, timezone as dt_timezone
from django.test import TestCase, SimpleTestCase
from django.contrib.auth.models import User
from django.db import connection

from dashboard.models import Message, Meeting
from dashboard.credential_crypto import (
    encrypt_user_message,
    decrypt_user_message,
    get_user_fernet,
    MESSAGE_PREFIX_V1,
)


class MessageCryptoPureTests(SimpleTestCase):
    databases = []

    def test_encrypt_and_decrypt_roundtrip_same_user(self):
        plain = "Meeting tomorrow at 3pm with Sarah"
        user_id = 42
        encrypted = encrypt_user_message(plain, user_id=user_id)

        self.assertTrue(encrypted.startswith(MESSAGE_PREFIX_V1))
        self.assertIn(f":{user_id}:", encrypted)
        self.assertNotIn(plain, encrypted)

        decrypted = decrypt_user_message(encrypted, user_id=user_id)
        self.assertEqual(decrypted, plain)

    def test_cross_user_isolation_rejects_decryption(self):
        plain = "Confidential chat payload"
        user_1 = 101
        user_2 = 202

        encrypted = encrypt_user_message(plain, user_id=user_1)

        # Attempting to decrypt specifying user_2 should be rejected
        with self.assertRaises(ValueError) as ctx:
            decrypt_user_message(encrypted, user_id=user_2)
        self.assertIn("Cross-user decryption forbidden", str(ctx.exception))

        # Attempting to decrypt with user_2's cipher directly must fail
        token = encrypted.split(':', 4)[4]
        user_2_cipher = get_user_fernet(user_2)
        from cryptography.fernet import InvalidToken
        with self.assertRaises(InvalidToken):
            user_2_cipher.decrypt(token.encode('ascii'))

    def test_legacy_plaintext_returned_unmodified(self):
        legacy = "Regular unencrypted message from an earlier backup"
        self.assertEqual(decrypt_user_message(legacy), legacy)
        self.assertEqual(decrypt_user_message(legacy, user_id=99), legacy)

    def test_double_encryption_prevented(self):
        plain = "Double encryption test"
        enc1 = encrypt_user_message(plain, user_id=1)
        enc2 = encrypt_user_message(enc1, user_id=1)
        self.assertEqual(enc1, enc2)


class EncryptedModelIntegrationTests(TestCase):
    def setUp(self):
        self.user_a = User.objects.create_user(username='user_a', password='Password123!')
        self.user_b = User.objects.create_user(username='user_b', password='Password123!')

    def test_message_body_encrypted_in_database_and_decrypted_in_python(self):
        plain_body = "Hey Olajire, let's catch up at 4pm on Zoom."
        plain_subject = "Catch up sync"

        msg = Message.objects.create(
            user=self.user_a,
            source='whatsapp',
            sender='Sarah',
            subject=plain_subject,
            body=plain_body,
            received_at=datetime.now(dt_timezone.utc),
        )

        # In Python memory, accessing msg.body returns plain text
        self.assertEqual(msg.body, plain_body)
        self.assertEqual(msg.subject, plain_subject)

        # In the raw database disk table, verify body is ciphertext
        with connection.cursor() as cursor:
            cursor.execute("SELECT body, subject FROM messages WHERE id = %s", [msg.id])
            row = cursor.fetchone()
            raw_db_body, raw_db_subject = row[0], row[1]

        self.assertTrue(raw_db_body.startswith(MESSAGE_PREFIX_V1))
        self.assertIn(f":{self.user_a.id}:", raw_db_body)
        self.assertNotIn(plain_body, raw_db_body)

        self.assertTrue(raw_db_subject.startswith(MESSAGE_PREFIX_V1))
        self.assertNotIn(plain_subject, raw_db_subject)

        # Reloading from DB via ORM transparently decrypts
        reloaded = Message.objects.get(id=msg.id)
        self.assertEqual(reloaded.body, plain_body)
        self.assertEqual(reloaded.subject, plain_subject)

    def test_meeting_original_message_encrypted_in_database(self):
        excerpt = "Sprint planning tomorrow at 10am in Conference Room B."
        meeting = Meeting.objects.create(
            user=self.user_a,
            title='Sprint Planning',
            starts_at=datetime.now(dt_timezone.utc),
            source='whatsapp',
            original_message=excerpt,
        )

        # In memory
        self.assertEqual(meeting.original_message, excerpt)

        # In raw database column
        with connection.cursor() as cursor:
            cursor.execute("SELECT original_message FROM meetings WHERE id = %s", [meeting.id])
            raw_db_msg = cursor.fetchone()[0]

        self.assertTrue(raw_db_msg.startswith(MESSAGE_PREFIX_V1))
        self.assertNotIn(excerpt, raw_db_msg)

        # Reloading
        reloaded = Meeting.objects.get(id=meeting.id)
        self.assertEqual(reloaded.original_message, excerpt)

    def test_api_search_matches_decrypted_content(self):
        msg = Message.objects.create(
            user=self.user_a,
            source='email',
            sender='alice@example.com',
            subject='Financial Review',
            body='Here is the quarterly budget review document.',
            received_at=datetime.now(dt_timezone.utc),
        )

        self.client.force_login(self.user_a)
        response = self.client.get('/api/search/?q=quarterly')
        self.assertEqual(response.status_code, 200)
        data = response.json()

        logs = data.get('logs', [])
        self.assertEqual(len(logs), 1)
        self.assertEqual(logs[0]['id'], msg.id)
        self.assertIn('quarterly budget', logs[0]['body_snippet'])
