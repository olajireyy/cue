"""Utilities for phone number normalization, vCard (.vcf) parsing, and sender alias resolution."""
import re
from typing import List, Dict, Optional


def normalize_phone_number(raw: str) -> str:
    """
    Normalize phone numbers into a standard searchable format (e.g. +2348012345678).
    Strips whitespace, parentheses, dashes, dots.
    """
    if not raw or not isinstance(raw, str):
        return ""
    clean = re.sub(r'[\s\(\)\-\.]+', '', raw.strip())
    if not clean:
        return ""

    # Replace leading international prefix 00 with +
    if clean.startswith('00'):
        clean = '+' + clean[2:]

    # Remove non-digit and non-plus characters
    clean = re.sub(r'[^\d\+]', '', clean)

    # If it starts with digits only and is 10-15 digits, prefix with +
    if clean.isdigit() and len(clean) >= 10:
        clean = '+' + clean

    return clean


def extract_phone_from_sender(sender: str) -> Optional[str]:
    """
    Extract a phone number candidate from a sender string.
    Handles formats like:
      - '+2348012345678'
      - 'Sarah (+2348012345678)'
      - '2348012345678@s.whatsapp.net'
      - 'Ada ~ +234 801 234 5678'
    """
    if not sender or not isinstance(sender, str):
        return None

    # Check for @s.whatsapp.net or @lid
    if '@' in sender:
        part = sender.split('@')[0]
        if part.isdigit() and len(part) >= 8:
            return normalize_phone_number(part)

    # Check for parentheses containing digits: e.g. (+2348012345678)
    paren_match = re.search(r'\(([\+\d\s\-\.]+)\)', sender)
    if paren_match:
        norm = normalize_phone_number(paren_match.group(1))
        if len(re.sub(r'\D', '', norm)) >= 7:
            return norm

    # Check for explicit phone number patterns
    phone_match = re.search(r'(\+?\d[\d\s\-\.]{7,16}\d)', sender)
    if phone_match:
        norm = normalize_phone_number(phone_match.group(1))
        if len(re.sub(r'\D', '', norm)) >= 7:
            return norm

    return None


def resolve_sender_alias(user, sender: str) -> str:
    """
    Resolve sender to user's saved ContactAlias display name if a phone number matches.
    If no alias is configured, returns sender as-is.
    """
    if not sender or not user or not getattr(user, 'pk', None):
        return sender

    from dashboard.models import ContactAlias

    phone = extract_phone_from_sender(sender)
    if not phone:
        # Check if the entire sender matches a saved phone number directly
        norm = normalize_phone_number(sender)
        if norm:
            phone = norm

    if not phone:
        return sender

    digits_only = re.sub(r'\D', '', phone)
    if not digits_only:
        return sender

    # Match exact or trailing suffix (last 9-10 digits to handle local vs international prefixes)
    candidates = [phone]
    if phone.startswith('+'):
        candidates.append(phone[1:])
    else:
        candidates.append('+' + phone)

    alias = ContactAlias.objects.filter(user=user, phone_number__in=candidates).first()
    if not alias and len(digits_only) >= 9:
        suffix = digits_only[-9:]
        alias = ContactAlias.objects.filter(user=user, phone_number__endswith=suffix).first()

    if alias:
        return alias.display_name

    return sender


def parse_vcard_content(vcf_text: str) -> List[Dict[str, str]]:
    """
    Parse a vCard (.vcf) formatted string and extract contact names and phone numbers.
    Supports vCard 2.1, 3.0, and 4.0 specifications with line unfolding.
    Returns a deduplicated list of dicts: [{'name': '...', 'phone': '...', 'raw_phone': '...'}]
    """
    if not vcf_text or not isinstance(vcf_text, str):
        return []

    # Unfold wrapped lines: lines starting with space or tab continue the previous line
    unfolded_lines: List[str] = []
    for line in vcf_text.splitlines():
        if line.startswith((' ', '\t')) and unfolded_lines:
            unfolded_lines[-1] += line[1:]
        else:
            unfolded_lines.append(line.strip())

    contacts: List[Dict[str, str]] = []
    seen_phones = set()

    current_fn = ""
    current_n_parts = []
    current_tels: List[str] = []
    in_vcard = False

    def save_current_card():
        name = current_fn.strip()
        if not name and current_n_parts:
            # Reconstruct from N: Family;Given;Additional;Prefix;Suffix
            parts = [p.strip() for p in current_n_parts if p.strip()]
            name = " ".join(reversed(parts)) if parts else ""

        if not name:
            name = "Unnamed Contact"

        for raw_tel in current_tels:
            clean_tel = normalize_phone_number(raw_tel)
            if clean_tel and len(re.sub(r'\D', '', clean_tel)) >= 6:
                if clean_tel not in seen_phones:
                    seen_phones.add(clean_tel)
                    contacts.append({
                        'name': name,
                        'phone': clean_tel,
                        'raw_phone': raw_tel,
                    })

    for line in unfolded_lines:
        upper = line.upper()
        if upper.startswith('BEGIN:VCARD'):
            in_vcard = True
            current_fn = ""
            current_n_parts = []
            current_tels = []
        elif upper.startswith('END:VCARD'):
            if in_vcard:
                save_current_card()
            in_vcard = False
        elif in_vcard:
            if upper.startswith('FN:') or upper.startswith('FN;'):
                parts = line.split(':', 1)
                if len(parts) == 2:
                    current_fn = parts[1].strip()
            elif upper.startswith('N:') or upper.startswith('N;'):
                parts = line.split(':', 1)
                if len(parts) == 2:
                    current_n_parts = [p.strip() for p in parts[1].split(';')]
            elif upper.startswith('TEL:') or upper.startswith('TEL;'):
                parts = line.split(':', 1)
                if len(parts) == 2:
                    tel_val = parts[1].strip()
                    if tel_val:
                        current_tels.append(tel_val)

    # In case the file ended without a trailing END:VCARD
    if in_vcard:
        save_current_card()

    return contacts
