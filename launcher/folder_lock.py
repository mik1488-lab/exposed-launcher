import hashlib
import hmac
import json
import os
import secrets
from pathlib import Path


class FolderLock:
    """Password gate used by the launcher before managing game/versions."""

    ITERATIONS = 600_000
    SALT_BYTES = 16
    KEY_BYTES = 32

    def __init__(self, settings_path):
        self.settings_path = Path(settings_path)

    def is_configured(self):
        return self.settings_path.is_file()

    def _derive(self, password, salt):
        return hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            self.ITERATIONS,
            dklen=self.KEY_BYTES,
        )

    def set_password(self, password):
        if not isinstance(password, str) or len(password) < 8:
            raise ValueError("Пароль должен содержать минимум 8 символов.")
        salt = secrets.token_bytes(self.SALT_BYTES)
        digest = self._derive(password, salt)
        self.settings_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": 1,
            "salt": salt.hex(),
            "hash": digest.hex(),
            "iterations": self.ITERATIONS,
        }
        temporary = self.settings_path.with_suffix(".tmp")
        temporary.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        try:
            os.chmod(temporary, 0o600)
        except OSError:
            pass
        temporary.replace(self.settings_path)

    def verify(self, password):
        try:
            payload = json.loads(self.settings_path.read_text(encoding="utf-8"))
            if payload.get("version") != 1:
                return False
            salt = bytes.fromhex(payload["salt"])
            expected = bytes.fromhex(payload["hash"])
            iterations = int(payload["iterations"])
            if iterations < 100_000 or iterations > 2_000_000:
                return False
            actual = hashlib.pbkdf2_hmac(
                "sha256", password.encode("utf-8"), salt, iterations,
                dklen=len(expected),
            )
            return hmac.compare_digest(actual, expected)
        except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError):
            return False
