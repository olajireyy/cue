"""Small, testable helpers for WhatsApp phone-number linking."""

import re


PAIRING_CODE_SCRIPT = r"""() => {
    // Current WhatsApp Web exposes the eight code characters directly. Read
    // this semantic attribute before falling back to rendered text.
    const codeCells = document.querySelector(
        '[data-testid="link-with-phone-number-code-cells"]'
    );
    if (codeCells) {
        const direct = codeCells.getAttribute('data-link-code');
        if (direct) return direct;
    }

    const roots = Array.from(document.querySelectorAll('main, [role="main"], section, div'));
    const hasContext = (node) => {
        const text = (node.innerText || '').toLowerCase();
        return text.includes('enter code on phone') ||
            text.includes('enter this code') ||
            text.includes('linking whatsapp account');
    };
    const scoped = roots.filter(hasContext).sort((a, b) =>
        (a.innerText || '').length - (b.innerText || '').length
    );
    const panel = scoped[0];
    if (!panel) return null;

    const candidates = Array.from(panel.querySelectorAll('*')).filter((node) => {
        const text = (node.innerText || '').trim();
        return text && text.length <= 24 && node.children.length <= 8;
    });

    for (const node of candidates) {
        const text = (node.innerText || '').trim().toUpperCase();
        const match = text.match(/^([A-Z0-9]{4})[\s-]+([A-Z0-9]{4})$/);
        if (match && `${match[1]}${match[2]}` !== 'LINKWITH') {
            return `${match[1]}-${match[2]}`;
        }

        const marker = `${node.getAttribute('data-testid') || ''} ${node.getAttribute('aria-label') || ''}`.toLowerCase();
        const compact = text.replace(/[^A-Z0-9]/g, '');
        if (marker.includes('code') && compact.length === 8) {
            return `${compact.slice(0, 4)}-${compact.slice(4)}`;
        }
    }

    for (const parent of candidates) {
        const cells = Array.from(parent.children)
            .map((node) => (node.innerText || '').trim().toUpperCase())
            .filter((text) => /^[A-Z0-9]$/.test(text));
        if (cells.length === 8) {
            const compact = cells.join('');
            return `${compact.slice(0, 4)}-${compact.slice(4)}`;
        }
    }
    return null;
}"""


def normalize_pairing_code(value):
    if not isinstance(value, str):
        return None
    compact = re.sub(r'[^A-Z0-9]', '', value.upper())
    if len(compact) != 8 or compact in {'WHATSAPP', 'LINKWITH'}:
        return None
    return f'{compact[:4]}-{compact[4:]}'


def extract_pairing_code(page):
    """Read a code from the contextual phone-link panel only."""
    return normalize_pairing_code(page.evaluate(PAIRING_CODE_SCRIPT))


def sanitize_provider_error(value):
    """Keep useful provider feedback without echoing the submitted phone number."""
    if not isinstance(value, str):
        return ''
    cleaned = re.sub(r'\+?\d[\d\s()\-]{6,}\d', '[phone number]', value)
    return ' '.join(cleaned.split())[:240]
