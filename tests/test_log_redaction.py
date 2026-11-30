"""The satellite token must not land in uvicorn's request logs."""

import logging
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "addons/pipecat_assist"))

from app import main  # noqa: F401  (importing the app installs the redaction)


class Capture(logging.Handler):
    def __init__(self):
        super().__init__()
        self.lines = []

    def emit(self, record):
        self.lines.append(record.getMessage())


class LogRedactionTests(unittest.TestCase):
    def capture(self, name):
        handler = Capture()
        logger = logging.getLogger(name)
        logger.addHandler(handler)
        self.addCleanup(logger.removeHandler, handler)
        return handler.lines

    def test_websocket_accept_line_hides_the_token(self):
        lines = self.capture("uvicorn.error")
        logging.getLogger("uvicorn.error").warning(  # uvicorn logs this at INFO with the same format
            '%s - "WebSocket %s" [accepted]',
            "192.168.1.55:58850",
            "/api/assist/esphome?token=example-secret&flow_id=openai-gpt-live-2",
        )
        self.assertEqual(
            lines,
            ['192.168.1.55:58850 - "WebSocket /api/assist/esphome?token=***&flow_id=openai-gpt-live-2" [accepted]'],
        )

    def test_access_line_hides_the_token(self):
        lines = self.capture("uvicorn.access")
        logging.getLogger("uvicorn.access").warning(
            '%s - "%s %s HTTP/%s" %d', "192.168.1.22:45234", "GET",
            "/api/assist/config?token=example-secret", "1.1", 401,
        )
        self.assertEqual(lines, ['192.168.1.22:45234 - "GET /api/assist/config?token=*** HTTP/1.1" 401'])


if __name__ == "__main__":
    unittest.main()
