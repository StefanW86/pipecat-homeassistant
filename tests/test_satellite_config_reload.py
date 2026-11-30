"""A config update ends running satellite sessions; the satellite reconnects with the new config."""

import sys
import unittest
from contextlib import suppress
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "addons/pipecat_assist"))

from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app import main
from tests.test_openai_live_ha import gpt_config


class SatelliteConfigReloadTests(unittest.TestCase):
    def setUp(self):
        config, _, _ = gpt_config("ws://127.0.0.1:1/v1/live/sessions")
        store = SimpleNamespace(load=lambda: config, update_from_public=lambda payload: config)

        async def echo_until_closed(runner_args):
            with suppress(Exception):
                while True:
                    await runner_args.websocket.send_text(await runner_args.websocket.receive_text())

        for target, value in (
            (main, {"STORE": store, "bot": echo_until_closed, "_schedule_ha_assist_warmup": lambda *a, **k: None}),
            (main.ESPHOME_PROVISIONER, {"request_scan": lambda: None}),
        ):
            for name, replacement in value.items():
                self.enterContext(patch.object(target, name, replacement))
        self.enterContext(patch("app.api_auth.is_authorized", return_value=True))
        self.client = TestClient(main.app)

    def test_config_update_closes_satellite_session_for_reconnect(self):
        with self.client.websocket_connect("/api/assist/esphome") as satellite:
            satellite.receive_text()  # hello
            satellite.send_text("ping")
            self.assertEqual(satellite.receive_text(), "ping")
            self.assertEqual(self.client.put("/api/assist/config", json={}).status_code, 200)
            satellite.send_text("ping")  # an open session would echo it instead of closing
            with self.assertRaises(WebSocketDisconnect) as closed:
                satellite.receive_text()
        self.assertEqual(closed.exception.code, 1012)

    def test_browser_relay_stays_open_on_config_update(self):
        with self.client.websocket_connect("/api/assist/browser/stream") as relay:
            relay.receive_text()  # hello
            self.assertEqual(self.client.put("/api/assist/config", json={}).status_code, 200)
            relay.send_text("ping")
            self.assertEqual(relay.receive_text(), "ping")
