"""Versioned encryption boundary for stored integration credentials and per-user message privacy."""
import base64
import hashlib
import hmac

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.db import models


PREFIX = 'cue:v1:'
MESSAGE_PREFIX_V1 = 'cue:msg:v1:'


def _fernet():
    material = getattr(settings, 'CUE_CREDENTIAL_KEY', '') or getattr(settings, 'SECRET_KEY', 'cue-default-secret')
    key = base64.urlsafe_b64encode(hashlib.sha256(material.encode('utf-8')).digest())
    return Fernet(key)


def get_user_fernet(user_id):
    """Derive a deterministic, cryptographically isolated Fernet cipher for a specific user ID."""
    material = getattr(settings, 'CUE_CREDENTIAL_KEY', '') or getattr(settings, 'SECRET_KEY', 'cue-default-secret')
    uid = str(user_id) if user_id is not None else '0'
    derived = hmac.new(
        key=material.encode('utf-8'),
        msg=f"cue:user-msg-key:{uid}".encode('utf-8'),
        digestmod=hashlib.sha256
    ).digest()
    return Fernet(base64.urlsafe_b64encode(derived))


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


def encrypt_bytes(value):
    """Encrypt binary integration state for storage in a text database column."""
    if not value:
        return ''
    return PREFIX + _fernet().encrypt(value).decode('ascii')


def decrypt_bytes(value):
    if not value:
        return b''
    if not value.startswith(PREFIX):
        raise ValueError('Cue found an invalid encrypted archive.')
    try:
        return _fernet().decrypt(value[len(PREFIX):].encode('ascii'))
    except InvalidToken as exc:
        raise ValueError('Cue cannot decrypt this archive. Check CUE_CREDENTIAL_KEY.') from exc


def encrypt_user_message(value, user_id=None):
    """
    Encrypt message text at rest using per-user derived Fernet cipher.
    Returns ciphertext formatted as 'cue:msg:v1:{user_id}:{token}'.
    If value is already encrypted, returns it unchanged.
    """
    if not value or not isinstance(value, str):
        return value
    if value.startswith(MESSAGE_PREFIX_V1) or value.startswith(PREFIX):
        return value

    uid = str(user_id) if user_id is not None else '0'
    cipher = get_user_fernet(uid) if uid != '0' else _fernet()
    token = cipher.encrypt(value.encode('utf-8')).decode('ascii')
    return f"{MESSAGE_PREFIX_V1}{uid}:{token}"


def decrypt_user_message(value, user_id=None):
    """
    Decrypt ciphertext formatted as 'cue:msg:v1:{user_id}:{token}' or legacy 'cue:v1:{token}'.
    If not encrypted, returns value as-is for backward compatibility.
    """
    if not value or not isinstance(value, str):
        return value
    if value.startswith(MESSAGE_PREFIX_V1):
        parts = value.split(':', 4)
        if len(parts) >= 5:
            token_user_id = parts[3]
            token = parts[4]
            if user_id is not None and str(user_id) != str(token_user_id):
                raise ValueError(
                    f"Cross-user decryption forbidden: message owned by user {token_user_id}, attempted by {user_id}."
                )
            cipher = get_user_fernet(token_user_id) if token_user_id != '0' else _fernet()
            try:
                return cipher.decrypt(token.encode('ascii')).decode('utf-8')
            except InvalidToken as exc:
                raise ValueError('Cannot decrypt message. Check CUE_CREDENTIAL_KEY.') from exc
    elif value.startswith(PREFIX):
        return decrypt_credential(value)
    return value


class EncryptedFieldDescriptor:
    """
    Descriptor providing transparent decryption when reading an EncryptedTextField attribute.
    """
    def __init__(self, field):
        self.field = field

    def __get__(self, instance, owner=None):
        if instance is None:
            return self
        val = instance.__dict__.get(self.field.attname)
        if val is None:
            return val
        user_id = getattr(instance, 'user_id', None)
        return decrypt_user_message(val, user_id=user_id)

    def __set__(self, instance, value):
        instance.__dict__[self.field.attname] = value


class EncryptedTextField(models.TextField):
    """
    Django TextField that transparently encrypts text at rest using per-user authenticated Fernet cipher.
    In Python memory, it decrypts automatically on access.
    In the database, it writes ciphertext formatted as 'cue:msg:v1:{user_id}:{token}'.
    """
    description = "Field-level encrypted text at rest with per-user key isolation"

    def contribute_to_class(self, cls, name, private_only=False):
        super().contribute_to_class(cls, name, private_only=private_only)
        setattr(cls, self.attname, EncryptedFieldDescriptor(self))

    def from_db_value(self, value, expression, connection):
        if value is None:
            return value
        return decrypt_user_message(value)

    def to_python(self, value):
        if value is None:
            return value
        return decrypt_user_message(value)

    def pre_save(self, model_instance, add):
        value = getattr(model_instance, self.attname)
        if value is None:
            return value
        user_id = getattr(model_instance, 'user_id', None)
        if user_id is None and hasattr(model_instance, 'user'):
            user_id = getattr(model_instance.user, 'pk', None)
        encrypted = encrypt_user_message(value, user_id=user_id)
        model_instance.__dict__[self.attname] = encrypted
        return encrypted

    def get_prep_value(self, value):
        if value is None:
            return value
        if isinstance(value, str) and (value.startswith(MESSAGE_PREFIX_V1) or value.startswith(PREFIX)):
            return value
        return encrypt_user_message(value)


