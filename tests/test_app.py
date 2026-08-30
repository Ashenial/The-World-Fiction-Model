import re
import unittest
from pathlib import Path


class TestAppUiConfig(unittest.TestCase):
    def test_text_area_heights_meet_streamlit_minimum(self):
        app_source = Path("app.py").read_text(encoding="utf-8")
        heights = [int(match) for match in re.findall(r"st\.text_area\([^)]*height\s*=\s*(\d+)", app_source)]

        self.assertTrue(heights, "Expected at least one configured text area height in app.py.")
        self.assertTrue(
            all(height >= 68 for height in heights),
            f"Found invalid text_area heights: {[height for height in heights if height < 68]}",
        )


if __name__ == "__main__":
    unittest.main()
