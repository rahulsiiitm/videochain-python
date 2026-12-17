from __future__ import annotations

import unittest
from unittest.mock import patch

from vidchain.doctor import _module_checks


class DoctorTests(unittest.TestCase):
    def test_missing_module_has_actionable_extra(self):
        with patch("vidchain.doctor.importlib.util.find_spec", return_value=None):
            [check] = _module_checks({"easyocr": "vidchain[ocr]"})

        self.assertEqual("fail", check.status)
        self.assertEqual('pip install "vidchain[ocr]"', check.fix)

    def test_available_module_passes_without_fix(self):
        with patch("vidchain.doctor.importlib.util.find_spec", return_value=object()):
            [check] = _module_checks({"networkx": "networkx"})

        self.assertEqual("pass", check.status)
        self.assertIsNone(check.fix)


if __name__ == "__main__":
    unittest.main()
