import unittest
from src.exporters.line_bot import LineExporter

class TestLineExporter(unittest.TestCase):
    def test_line_exporter_initialization(self):
        exporter = LineExporter(channel_access_token="test_token", to_id="C123")
        self.assertEqual(exporter.channel_access_token, "test_token")
        self.assertEqual(exporter.to_id, "C123")

    def test_send_without_token(self):
        exporter = LineExporter(channel_access_token="", to_id="")
        self.assertFalse(exporter.send_flex_message("user_123", {"urgency_level": "HIGH"}))

if __name__ == "__main__":
    unittest.main()
