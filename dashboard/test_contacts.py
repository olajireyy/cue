import json
from django.test import TestCase
from django.contrib.auth.models import User
from dashboard.models import ContactAlias, Message
from dashboard.contacts import (
    normalize_phone_number,
    extract_phone_from_sender,
    resolve_sender_alias,
    parse_vcard_content,
)
from dashboard.services import ingest_message


class ContactHelperTests(TestCase):
    def test_normalize_phone_number(self):
        self.assertEqual(normalize_phone_number("+234 801 234 5678"), "+2348012345678")
        self.assertEqual(normalize_phone_number("00234 801-234-5678"), "+2348012345678")
        self.assertEqual(normalize_phone_number("(234) 801.234.5678"), "+2348012345678")
        self.assertEqual(normalize_phone_number(""), "")

    def test_extract_phone_from_sender(self):
        self.assertEqual(extract_phone_from_sender("Sarah (+2348012345678)"), "+2348012345678")
        self.assertEqual(extract_phone_from_sender("+2348012345678"), "+2348012345678")
        self.assertEqual(extract_phone_from_sender("2348012345678@s.whatsapp.net"), "+2348012345678")
        self.assertIsNone(extract_phone_from_sender("Direct Ingest"))

    def test_parse_vcard_content(self):
        sample_vcf = """BEGIN:VCARD
VERSION:3.0
FN:Dr. Sarah Johnson
N:Johnson;Sarah;;Dr.;
TEL;TYPE=CELL:+234 801 234 5678
EMAIL:sarah@example.com
END:VCARD
BEGIN:VCARD
VERSION:3.0
FN:Prof. Adebayo
TEL;TYPE=WORK:+234 802 987 6543
END:VCARD
"""
        parsed = parse_vcard_content(sample_vcf)
        self.assertEqual(len(parsed), 2)
        self.assertEqual(parsed[0]['name'], "Dr. Sarah Johnson")
        self.assertEqual(parsed[0]['phone'], "+2348012345678")
        self.assertEqual(parsed[1]['name'], "Prof. Adebayo")
        self.assertEqual(parsed[1]['phone'], "+2348029876543")


class ContactApiAndIngestionTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='contact_user', password='Password123!')

    def test_contact_create_and_resolve_in_ingest(self):
        # 1. Create a contact alias for Dr. Sarah
        ContactAlias.objects.create(
            user=self.user,
            phone_number="+2348012345678",
            display_name="Dr. Sarah Johnson",
            source="manual"
        )

        # 2. Ingest a message with sender being raw phone number
        result = ingest_message(
            user=self.user,
            source='whatsapp',
            sender='Sarah (+2348012345678)',
            body='Meeting tomorrow at 10am in Faculty Board Room',
        )

        # 3. Message sender should be resolved to Dr. Sarah Johnson
        msg = result.message
        self.assertEqual(msg.sender, "Dr. Sarah Johnson")

        # 4. Extracted meeting should also have the resolved sender
        meeting = result.meetings[0]
        self.assertEqual(meeting.sender_display, "Dr. Sarah Johnson")
        self.assertEqual(meeting.source_caption, "From Dr. Sarah Johnson")

    def test_contacts_api_crud(self):
        self.client.force_login(self.user)

        # Create
        res_create = self.client.post('/api/contacts/save/', data=json.dumps({
            'display_name': 'Prof. Adebayo',
            'phone_number': '+234 802 987 6543',
        }), content_type='application/json')
        self.assertEqual(res_create.status_code, 200)
        c_id = res_create.json()['contact']['id']

        # List
        res_list = self.client.get('/api/contacts/')
        self.assertEqual(res_list.status_code, 200)
        contacts = res_list.json()['contacts']
        self.assertEqual(len(contacts), 1)
        self.assertEqual(contacts[0]['display_name'], 'Prof. Adebayo')
        self.assertEqual(contacts[0]['phone_number'], '+2348029876543')

        # Delete
        res_del = self.client.post(f'/api/contacts/{c_id}/delete/')
        self.assertEqual(res_del.status_code, 200)
        self.assertEqual(ContactAlias.objects.filter(user=self.user).count(), 0)

    def test_vcf_import_preview_and_save(self):
        self.client.force_login(self.user)
        sample_vcf = """BEGIN:VCARD
VERSION:3.0
FN:Alex Mercer
TEL;TYPE=CELL:+2348055555555
END:VCARD
"""
        # Preview
        res_preview = self.client.post('/api/contacts/import-vcf/', data=json.dumps({
            'vcf_content': sample_vcf,
            'preview': True,
        }), content_type='application/json')
        self.assertEqual(res_preview.status_code, 200)
        self.assertTrue(res_preview.json()['preview'])
        self.assertEqual(res_preview.json()['count'], 1)

        # Save
        res_save = self.client.post('/api/contacts/import-vcf/', data=json.dumps({
            'vcf_content': sample_vcf,
            'preview': False,
        }), content_type='application/json')
        self.assertEqual(res_save.status_code, 200)
        self.assertEqual(res_save.json()['imported_count'], 1)

        # Verify DB
        saved = ContactAlias.objects.filter(user=self.user).first()
        self.assertIsNotNone(saved)
        self.assertEqual(saved.display_name, 'Alex Mercer')
        self.assertEqual(saved.phone_number, '+2348055555555')

    def test_vcf_import_deduplication_and_pagination(self):
        self.client.force_login(self.user)

        # Import payload with duplicates within the list and re-uploading an existing number
        contacts_payload = [
            {'name': 'Alex Mercer Updated', 'phone': '+2348055555555'},  # Existing number
            {'name': 'Duplicate Person A', 'phone': '+2348011112222'},
            {'name': 'Duplicate Person A Second', 'phone': '+2348011112222'},  # Duplicate phone
            {'name': 'Person B', 'phone': '+2348033334444'},
        ]

        res = self.client.post('/api/contacts/import-vcf/', data=json.dumps({
            'contacts': contacts_payload,
            'preview': False,
        }), content_type='application/json')
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data['success'])
        # Total unique phone numbers should be 3 in DB
        self.assertEqual(ContactAlias.objects.filter(user=self.user).count(), 3)
        self.assertEqual(data['total_count'], 3)

        # Test pagination
        res_page = self.client.get('/api/contacts/?page=1&page_size=2')
        self.assertEqual(res_page.status_code, 200)
        page_data = res_page.json()
        self.assertEqual(page_data['total_count'], 3)
        self.assertEqual(page_data['total_pages'], 2)
        self.assertEqual(page_data['page'], 1)
        self.assertEqual(len(page_data['contacts']), 2)

