"""
email_watcher.py - Scans your email inbox for new messages via IMAP.

WHAT IS IMAP?
    IMAP (Internet Message Access Protocol) is how email apps talk to
    email servers. When you open Gmail in your browser, it uses a web
    interface. When Outlook or Thunderbird reads your Gmail, they use IMAP.
    
    We're doing the same thing — connecting to your email server and
    reading messages, just like an email app would.

HOW IT WORKS:
    1. Connect to the IMAP server (e.g., imap.gmail.com) with SSL (encrypted)
    2. Log in with your email and password
    3. Select the INBOX folder
    4. Search for UNSEEN (unread) emails
    5. Fetch each email's subject and body
    6. Return the raw message data for the extractor to process

GMAIL SETUP:
    Gmail blocks normal password login. You need an "App Password":
    1. Go to myaccount.google.com → Security → 2-Step Verification (enable it)
    2. At the bottom of that page → App passwords
    3. Create one for "Mail" → it gives you a 16-character password
    4. Use THAT password (not your normal Gmail password) in email_accounts.json

COMPANY EMAIL:
    Ask your IT team for:
    - IMAP server address (e.g., mail.bitrowtech.com or outlook.office365.com)
    - IMAP port (usually 993 for SSL)
    - Whether IMAP is enabled for your account
"""

import imaplib
import email
from email.header import decode_header
from datetime import datetime
from typing import Optional
from dataclasses import dataclass


from cue.extractor.cleaner import clean_html_to_text, is_promotional_or_digest


@dataclass
class RawEmail:
    """
    Holds the raw data from one email before it goes to the extractor.
    """
    sender: str
    subject: str
    body: str
    received_at: datetime
    message_id: str  # Unique ID from the email server — prevents duplicates
    provider_id: str = ""


def _decode_header_value(value) -> str:
    """
    Email headers (subject, sender) can be encoded in weird ways.
    This function decodes them into normal readable strings.
    """
    if value is None:
        return ""
    
    decoded_parts = decode_header(value)
    result = []
    for part, charset in decoded_parts:
        if isinstance(part, bytes):
            result.append(part.decode(charset or 'utf-8', errors='replace'))
        else:
            result.append(part)
    return ' '.join(result)


def _extract_body(msg) -> str:
    """
    Extract the clean plain text body from an email message.
    If HTML only exists, converts it cleanly to plain readable text without CSS or tags.
    """
    body = ""
    is_html = False

    if msg.is_multipart():
        for part in msg.walk():
            content_type = part.get_content_type()
            if part.get('Content-Disposition') is not None:
                continue

            if content_type == 'text/plain':
                payload = part.get_payload(decode=True)
                if payload:
                    charset = part.get_content_charset() or 'utf-8'
                    body = payload.decode(charset, errors='replace')
                    is_html = False
                    break

            elif content_type == 'text/html' and not body:
                payload = part.get_payload(decode=True)
                if payload:
                    charset = part.get_content_charset() or 'utf-8'
                    body = payload.decode(charset, errors='replace')
                    is_html = True
    else:
        payload = msg.get_payload(decode=True)
        if payload:
            charset = msg.get_content_charset() or 'utf-8'
            body = payload.decode(charset, errors='replace')
            if msg.get_content_type() == 'text/html':
                is_html = True

    if is_html or ("<" in body and ">" in body):
        body = clean_html_to_text(body)

    return body.strip()



def fetch_unseen_emails(
    host: str,
    email_address: str,
    password: str,
    port: int = 993,
    folder: str = "INBOX",
    max_emails: int = 30,
    since_datetime: Optional[datetime] = None,
) -> list[RawEmail]:
    """
    Connect to an email account via IMAP and fetch unread emails strictly from
    the specified cutoff time (since_datetime) to the future.

    Args:
        host: IMAP server address (e.g., "imap.gmail.com")
        email_address: Your email (e.g., "jibril@bitrowtech.com")
        password: Your password or app password
        port: IMAP port (993 for SSL, which is standard)
        folder: Which folder to check (default: INBOX)
        max_emails: Max number of emails to fetch per run
        since_datetime: Earliest datetime to accept (e.g. account connection time).
                        Historical emails received before this time will NOT be processed.

    Returns:
        List of RawEmail objects ready for the extractor.
    """
    emails = []

    # If no cutoff given, default to 24 hours ago to safeguard against fetching old history
    if since_datetime is None:
        from datetime import timedelta
        since_datetime = datetime.now() - timedelta(hours=24)

    try:
        # Step 1: Connect to the server with SSL (encrypted connection)
        print(f"[EMAIL] Connecting to {host}:{port}...")
        mail = imaplib.IMAP4_SSL(host, port)

        # Step 2: Log in
        print(f"[EMAIL] Logging in as {email_address}...")
        mail.login(email_address, password)

        # Step 3: Select the folder to read from
        mail.select(folder)

        # Step 4: Search for UNSEEN emails with IMAP date criteria (SINCE)
        # Format date as DD-Mon-YYYY (e.g., "19-Aug-2026")
        since_date_str = since_datetime.strftime("%d-%b-%Y")
        
        status, message_ids = mail.search(None, f'(UNSEEN SINCE "{since_date_str}")')
        if status != 'OK' or not message_ids or not message_ids[0]:
            # Fallback search if server doesn't support combined query
            status, message_ids = mail.search(None, 'UNSEEN')

        if status != 'OK' or not message_ids or not message_ids[0]:
            print("[EMAIL] No new emails found")
            mail.logout()
            return emails

        # message_ids comes as bytes like b'1 2 3' — split into individual IDs
        id_list = message_ids[0].split()

        # Limit how many we process per run (take the most recent ones)
        id_list = id_list[-max_emails:]
        print(f"[EMAIL] Found {len(id_list)} candidate unread email(s)")

        # Step 5: Fetch and filter each email
        for email_id in id_list:
            try:
                # FETCH the full email content
                status, msg_data = mail.fetch(email_id, '(RFC822)')

                if status != 'OK' or not msg_data or not msg_data[0]:
                    continue

                # Parse the raw email bytes into a Python email object
                raw_email = msg_data[0][1]
                msg = email.message_from_bytes(raw_email)

                # Parse the date — emails have a 'Date' header
                date_str = msg.get('Date')
                try:
                    received_at = email.utils.parsedate_to_datetime(date_str) if date_str else datetime.now()
                except (TypeError, ValueError):
                    received_at = datetime.now()

                # STRICT CUTOFF FILTER: Discard any email received before the account connection time
                if since_datetime:
                    rec_comp = received_at
                    since_comp = since_datetime
                    if rec_comp.tzinfo is not None and since_comp.tzinfo is None:
                        since_comp = since_comp.replace(tzinfo=rec_comp.tzinfo)
                    elif rec_comp.tzinfo is None and since_comp.tzinfo is not None:
                        rec_comp = rec_comp.replace(tzinfo=since_comp.tzinfo)

                    if rec_comp < since_comp:
                        print(f"[EMAIL] Skipping historical email received at {received_at} (before connected cutoff {since_datetime})")
                        continue

                # Extract headers and body
                sender = _decode_header_value(msg.get('From', ''))
                subject = _decode_header_value(msg.get('Subject', ''))
                body = _extract_body(msg)
                msg_id = msg.get('Message-ID') or str(email_id)

                # Skip promotional newsletters, digests, job alerts
                if is_promotional_or_digest(sender=sender, subject=subject, body=body):
                    print(f"[EMAIL] Skipping marketing/digest from {sender[:35]}: '{subject[:35]}'")
                    continue

                raw = RawEmail(
                    sender=sender,
                    subject=subject,
                    body=body,
                    received_at=received_at,
                    message_id=msg_id
                )
                emails.append(raw)

                print(f"[EMAIL]   From: {sender[:40]}")
                print(f"[EMAIL]   Subject: {subject[:50]}")
                print(f"[EMAIL]   Received: {received_at.strftime('%Y-%m-%d %H:%M')}")

            except Exception as e:
                print(f"[EMAIL] Error processing email {email_id}: {e}")
                continue

        # Step 6: Clean up
        mail.logout()
        print(f"[EMAIL] Done — fetched {len(emails)} valid new email(s)")

    except imaplib.IMAP4.error as e:
        print(f"[EMAIL] IMAP error: {e}")
        print("[EMAIL] Check your email/password and IMAP server settings")
    except ConnectionRefusedError:
        print(f"[EMAIL] Could not connect to {host}:{port}")
        print("[EMAIL] Check the server address and your internet connection")
    except Exception as e:
        print(f"[EMAIL] Unexpected error: {e}")

    return emails


def test_email_connection(host: str, email_address: str, password: str, port: int = 993) -> tuple[bool, str]:
    """
    Test authenticating with an email provider (Gmail, Outlook, custom company IMAP).
    Returns (success: bool, message: str).
    """
    try:
        mail = imaplib.IMAP4_SSL(host, port)
        mail.login(email_address, password)
        mail.logout()
        return True, f"Successfully authenticated with {email_address} on {host}:{port}!"
    except imaplib.IMAP4.error as e:
        err_msg = str(e)
        if "AUTHENTICATIONFAILED" in err_msg.upper() or "INVALID CREDENTIALS" in err_msg.upper():
            if "GMAIL" in host.upper():
                return False, "Authentication failed. For Gmail, you must use a Google App Password (not your normal password). Visit myaccount.google.com/apppasswords to create one."
            return False, f"Authentication failed: Invalid email or password."
        return False, f"IMAP Error: {err_msg}"
    except ConnectionRefusedError:
        return False, f"Could not connect to server {host} on port {port}. Please check the hostname and port."
    except Exception as e:
        return False, f"Connection error: {str(e)}"

