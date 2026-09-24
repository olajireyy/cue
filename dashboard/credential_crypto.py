"""Versioned encryption boundary for stored integration credentials."""
import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings


PREFIX = 'cue:v1:'


def _fernet():
    material = settings.CUE_CREDENTIAL_KEY or settings.SECRET_KEY
    key = base64.urlsafe_b64encode(hashlib.sha256(material.encode('utf-8')).digest())
    return Fernet(key)


def encrypt_credential(value):
    value = value or ''
    if not value or value.startswith(PREFIX):
        return value
    return PREFIX + _fernet().encrypt(value.encode('utf-8')).decode('ascii')


def decrypt_credential(value):
    value = value or ''
    if not value.startswith(PREFIX):
        return value
    try:
        return _fernet().decrypt(value[len(PREFIX):].encode('ascii')).decode('utf-8')
    except InvalidToken as exc:
        raise ValueError('Cue cannot decrypt this credential. Check CUE_CREDENTIAL_KEY.') from exc
