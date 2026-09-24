"""
cleaner.py - HTML sanitization, newsletter/digest filtering, and URL safety for Cue.

Prevents false positive meetings caused by:
1. Raw HTML/CSS tags (e.g. table[class=full], <style> triggering "class" or "session")
2. Marketing newsletters and digests (Quora, Alison, Selar, Indeed job alerts, LinkedIn digests)
3. Irrelevant URLs (W3C DTDs, tracking pixels, image CDNs, social sharing links)
"""

import re
import html
from typing import Optional


def clean_html_to_text(raw_html: str) -> str:
    """
    Strips all HTML tags, style/script blocks, doctypes, and decodes HTML entities into clean readable text.
    """
    if not raw_html or not isinstance(raw_html, str):
        return ""

    text = raw_html

    # 1. Remove style, script, head, noscript, iframe blocks and contents
    text = re.sub(r'<(style|script|head|noscript|iframe)[^>]*>.*?</\1>', ' ', text, flags=re.DOTALL | re.IGNORECASE)

    # 2. Remove HTML comments
    text = re.sub(r'<!--.*?-->', ' ', text, flags=re.DOTALL)

    # 3. Replace block tags and breaks with newlines
    text = re.sub(r'<(?:br|p|div|tr|h[1-6]|li|section|article)[^>]*>', '\n', text, flags=re.IGNORECASE)

    # 4. Remove all remaining HTML tags
    text = re.sub(r'<[^>]+>', ' ', text)

    # 5. Decode HTML entities (&amp;, &nbsp;, &#39;, etc.)
    text = html.unescape(text)

    # 6. Normalize whitespace
    lines = [re.sub(r'[ \t]+', ' ', line).strip() for line in text.splitlines()]
    clean = '\n'.join([line for line in lines if line])

    return clean.strip()


def is_promotional_or_digest(sender: str = "", subject: str = "", body: str = "") -> bool:
    """
    Detects whether an email or message is a promotional newsletter, digest, job alert, or social notification.
    Returns True if the message should be ignored from calendar meeting extraction.
    """
    sender_lower = (sender or "").lower()
    subject_lower = (subject or "").lower()
    body_lower = (body or "").lower()

    # 1. Exception: If the message explicitly has a live video conference or calendar invite, let it pass
    calendar_indicators = [
        "zoom.us/j/", "meet.google.com/", "teams.microsoft.com", "webex.com",
        "calendar.google.com", "BEGIN:VCALENDAR", "invite.ics"
    ]
    if any(k in body_lower or k in subject_lower for k in calendar_indicators):
        return False

    # 2. Check known promotional, digest, job alert, and newsletter domains
    marketing_domains = [
        "quora.com", "alison.com", "indeed.com", "selar.co",
        "jobalert", "digest", "newsletter", "marketing", "promotions", "promo",
        "linkedin.com", "medium.com", "substack.com", "mailchimp", "sendgrid",
        "postman.com", "canva.com", "coursera.org", "udemy.com"
    ]
    if any(domain in sender_lower for domain in marketing_domains):
        return True

    # 3. Check marketing / digest keywords in Subject and Body
    promo_phrases = [
        "top stories for", "quora digest", "job alert", "want fewer emails",
        "manage your email preferences", "view in web browser", "view in browser",
        "share on social", "email_optout", "unsubscribe from this type of email",
        "connect with us on social media", "stop receiving these emails",
        "privacy policy | unsubscribe", "all rights reserved. unsubscribe",
        "view this email in your browser", "update your preferences",
        "you are receiving this email because you subscribed"
    ]
    matches = sum(1 for phrase in promo_phrases if phrase in body_lower or phrase in subject_lower)
    if matches >= 1 and ("unsubscribe" in body_lower or "opt-out" in body_lower or "preference" in body_lower):
        return True

    # Common service adverts forwarded through group chats do not belong in
    # reminder review, even when their sales copy mentions deadlines/classes.
    chat_ad_phrases = [
        "project developer available", "what i offer:", "affordable rates",
        "deposit to start", "dm me your", "balance on delivery",
    ]
    if sum(1 for phrase in chat_ad_phrases if phrase in body_lower) >= 2:
        return True

    transactional_phrases = [
        "thanks for your order", "order is processing", "billing address",
        "shipping address", "payment method", "thanks for shopping with us",
    ]
    if sum(1 for phrase in transactional_phrases if phrase in body_lower) >= 2:
        return True

    operational_phrases = [
        "cronjob failed", "last execution attempt", "last status:",
        "success notification", "execution of your cronjob",
    ]
    if sum(1 for phrase in operational_phrases if phrase in body_lower) >= 2:
        return True

    recruiting_pitch = [
        "actively looking for specialists", "flexible, project-based work",
        "set up your profile", "available assessments",
    ]
    if sum(1 for phrase in recruiting_pitch if phrase in body_lower) >= 2:
        return True

    return False


def is_valid_location_url(url: str) -> bool:
    """
    Determines if a URL is a valid meeting/location link and NOT an asset, tracking link, or DTD.
    """
    if not url:
        return False
    u = url.lower()

    # Reject tracking pixels, assets, DTDs, and stylesheets
    invalid_extensions = ('.png', '.jpg', '.jpeg', '.gif', '.svg', '.webp', '.ico', '.css', '.dtd', '.js', '.woff', '.woff2', '.ttf')
    if any(u.endswith(ext) or ext + '?' in u for ext in invalid_extensions):
        return False

    # Reject known non-meeting domains
    invalid_domains = [
        'w3.org', 'google-analytics.com', 'doubleclick.net', 'googletagmanager.com',
        'facebook.com/sharer', 'twitter.com/share', 'linkedin.com/share',
        'alison-static.net', 'files.selar.co', 'assets.unlayer.com', 'schema.org'
    ]
    if any(d in u for d in invalid_domains):
        return False

    return True
