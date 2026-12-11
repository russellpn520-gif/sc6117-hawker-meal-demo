import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest


class TeamPhotoAccessTests(unittest.TestCase):
    KEY = "test-provider-value-with-no-real-access"
    CODE = "fictional-team-code-01"
    A = "a" * 32
    B = "b" * 32

    def setUp(self):
        self.config = {"OPENAI_API_KEY": self.KEY}
        self.enterContext(patch("photo_access._cloud_secret", side_effect=lambda name: self.config.get(name, "")))
        self.enterContext(patch("photo_access.read_api_key", side_effect=AssertionError("public call read a local key")))
        self.enterContext(patch("photo_access.local_setting", side_effect=AssertionError("public call read local config")))

    def open(self, device, *, coach=True):
        app = AppTest.from_string(f"""
import streamlit as st
from photo_access import coach_api_key, photo_api_key
key = {"coach_api_key" if coach else "photo_api_key"}(public_demo=True)
st.session_state.result = "granted" if key == {self.KEY!r} else ("denied" if not key else "unexpected key")
""")
        app.session_state["diary_token"] = device
        app.session_state["ui_lang"] = "en"
        return app.run()

    def check(self, app, expected):
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["result"], expected)
        # Include rendered widget protos and hints, not the AppTest script source.
        visible = "\n".join(str(element.proto) for element in app if hasattr(element, "proto"))
        self.assertNotIn(self.KEY, visible)

    def test_new_public_visitor_can_scan_without_any_access_code(self):
        for device in (self.A, None):
            app = self.open(device, coach=False)
            self.check(app, "granted")
            self.assertFalse(app.text_input)
        self.config["OPENAI_API_KEY"] = ""
        self.check(self.open(self.A, coach=False), "denied")

    def test_public_coach_uses_server_key_on_new_devices(self):
        for device in (self.A, self.B, None):
            app = self.open(device)
            self.check(app, "granted")
            self.assertFalse(app.text_input)
        self.config["TEAM_COACH_CODE"] = self.CODE
        self.check(self.open(self.B), "granted")

    def test_coach_without_provider_offers_quick_actions(self):
        self.config.clear()
        app = self.open(self.A)
        self.check(app, "denied")
        self.assertFalse(app.text_input)
        self.assertIn("quick actions", app.info[0].value)
