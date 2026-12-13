import hashlib
import hmac

from django.contrib.auth.hashers import BasePasswordHasher


class LegacyPBKDF2Hasher(BasePasswordHasher):
    """Checks passwords saved by the earlier SQLite version. Django re-hashes them at next sign-in."""
    algorithm = "legacy_pbkdf2"

    def verify(self, password, encoded):
        _, iterations, salt, digest = encoded.split("$")
        test = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(iterations))
        return hmac.compare_digest(test.hex(), digest)

    def encode(self, password, salt, iterations=None):
        raise NotImplementedError("Only used to verify old passwords")

    def must_update(self, encoded):
        return True

    def harden_runtime(self, password, encoded):
        pass
