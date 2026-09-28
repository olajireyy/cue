"""Create deployment keys in an ignored file, never in console logs."""
import base64
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = 'Write a new VAPID keypair to .cue-secrets/render-push.env (keep it private).'

    def handle(self, *args, **options):
        target = Path(settings.BASE_DIR) / '.cue-secrets' / 'render-push.env'
        target.parent.mkdir(parents=True, exist_ok=True)
        key = ec.generate_private_key(ec.SECP256R1())
        private = key.private_numbers().private_value.to_bytes(32, 'big')
        public = key.public_key().public_bytes(
            serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint,
        )
        encode = lambda value: base64.urlsafe_b64encode(value).rstrip(b'=').decode('ascii')
        try:
            with target.open('x', encoding='ascii') as output:
                output.write(f'CUE_VAPID_PRIVATE_KEY={encode(private)}\nCUE_VAPID_PUBLIC_KEY={encode(public)}\n')
            target.chmod(0o600)
        except FileExistsError as exc:
            raise CommandError(f'{target} already exists. Reuse those keys; do not rotate them on deploy.') from exc
        self.stdout.write(self.style.SUCCESS(f'Keys saved to {target}. Copy the two values into Render Environment.'))
