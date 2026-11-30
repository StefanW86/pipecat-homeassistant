"""Keep the satellite token, sent as a query parameter, out of uvicorn's request logs."""

from __future__ import annotations

import logging
import re

_TOKEN = re.compile(r"(token=)[^&\s\"]+")


def _redact(value):
    return _TOKEN.sub(r"\1***", value) if isinstance(value, str) else value


class TokenRedactionFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = _redact(record.msg)
        if isinstance(record.args, tuple):
            record.args = tuple(_redact(arg) for arg in record.args)
        return True


def install_token_redaction() -> None:
    """Filter the loggers uvicorn writes request lines to (HTTP access and WebSocket accept)."""

    for name in ("uvicorn.access", "uvicorn.error"):
        logging.getLogger(name).addFilter(TokenRedactionFilter())
