from unittest import TestCase

from cue.watchers.whatsapp_pairing import normalize_pairing_code, sanitize_provider_error


class PairingHelpersTests(TestCase):
    def test_normalizes_formatted_or_split_codes(self):
        self.assertEqual(normalize_pairing_code('abcd 1234'), 'ABCD-1234')
        self.assertEqual(normalize_pairing_code('A B C D - 1 2 3 4'), 'ABCD-1234')
        self.assertEqual(normalize_pairing_code('R,K,M,S,9,Z,J,E'), 'RKMS-9ZJE')

    def test_rejects_incomplete_or_page_copy(self):
        self.assertIsNone(normalize_pairing_code('ABC-123'))
        self.assertIsNone(normalize_pairing_code('WhatsApp'))
        self.assertIsNone(normalize_pairing_code('Link with'))

    def test_provider_error_does_not_echo_phone_number(self):
        text = sanitize_provider_error('The number +234 801 234 5678 is invalid')
        self.assertNotIn('234', text)
        self.assertIn('[phone number]', text)
