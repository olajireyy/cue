import re


def frontend_headers(headers, path, url):
    # Vite fingerprints these URLs; a new build gets a different URL.
    if re.search(r'^/assets/.+-[A-Za-z0-9_-]{8,}\.[^/]+$', url):
        headers['Cache-Control'] = 'public, max-age=31536000, immutable'
    elif url in ('/index.html', '/sw.js', '/manifest.webmanifest'):
        headers['Cache-Control'] = 'no-cache'
