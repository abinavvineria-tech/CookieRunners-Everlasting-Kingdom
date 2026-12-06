"""Secret redaction for logs.

Anything that ends up in a log file or history entry passes through
:func:`redact` first. Passwords, passphrases and private-key material
are never passed to the logger by the application in the first place;
redaction is defence-in-depth for exception messages that might echo
user input.
"""

from __future__ import annotations

import logging
import re

MASK = "***"

_PATTERNS = (
    re.compile(r"(?i)(password|passphrase|passwd|pwd)(\s*[:=]\s*)\S+"),
    re.compile(r"(?i)(--password|--passphrase)(\s+)\S+"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.DOTALL),
)


def redact(text: object, secrets: tuple[str, ...] = ()) -> str:
    """Replace known secrets and secret-shaped patterns with ``***``."""
    out = str(text)
    cleaned: list[str] = []
    for secret in secrets:
        if secret:
            cleaned.append(secret)
    # Longest first so overlapping secrets redact cleanly.
    for secret in sorted(set(cleaned), key=len, reverse=True):
        out = out.replace(secret, MASK)
    for pattern in _PATTERNS:
        out = pattern.sub(lambda m: (m.group(1) + m.group(2) + MASK) if m.lastindex and m.lastindex >= 2 else MASK, out)
    return out


class RedactingFilter(logging.Filter):
    """Logging filter that redacts every record's rendered message."""

    def __init__(self, secrets: tuple[str, ...] = ()) -> None:
        super().__init__()
        self._secrets = secrets

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            rendered = record.getMessage()
        except Exception:
            return True
        record.msg = redact(rendered, self._secrets)
        record.args = ()
        return True


def get_diagnostic_logger(path, secrets: tuple[str, ...] = ()) -> logging.Logger:
    """File logger for diagnostics; the file itself is created 0600."""
    import os
    from pathlib import Path

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    name = "everbloom_ssh.diagnostic"
    logger = logging.getLogger(name)
    if any(isinstance(h, logging.FileHandler) and Path(h.baseFilename) == path for h in logger.handlers):
        return logger
    if not path.exists():
        fd = os.open(path, os.O_WRONLY | os.O_CREAT, 0o600)
        os.close(fd)
    handler = logging.FileHandler(path, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    handler.addFilter(RedactingFilter(secrets))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    return logger
