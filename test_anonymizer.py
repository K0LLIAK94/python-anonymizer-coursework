"""Автоматические тесты: python -m unittest -v."""
import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from anonymizer import TextAnonymizer, main


class TestTextAnonymizer(unittest.TestCase):
    def setUp(self):
        self.tool = TextAnonymizer()

    def test_phone(self):
        result, stats = self.tool.anonymize("+7 (000) 123-45-67, 80001112233")
        self.assertEqual(result, "+* (***) ***-**-**, ***********")
        self.assertEqual(stats["phone"], 2)

    def test_email(self):
        result, stats = self.tool.anonymize("student@example.com.")
        self.assertEqual(result, "***@example.com.")
        self.assertEqual(stats["email"], 1)

    def test_cards(self):
        result, stats = self.tool.anonymize("0000-1111-2222-3333 0000111122223333")
        self.assertEqual(result, "****-****-****-**** ****************")
        self.assertEqual(stats["card"], 2)
        self.assertEqual(stats["phone"], 0)

    def test_url_overlap(self):
        url = "https://example.com/?email=user@example.com"
        result, stats = self.tool.anonymize(url + ".")
        self.assertEqual(result, "*" * len(url) + ".")
        self.assertEqual(stats["url"], 1)
        self.assertEqual(stats["email"], 0)

    def test_dates(self):
        result, stats = self.tool.anonymize("23.12.2026 / 2026-12-23 / 23/12/2026")
        self.assertEqual(result, "**.**.**** / ****-**-** / **/**/****")
        self.assertEqual(stats["date"], 3)

    def test_plain_text(self):
        text = "Обычный текст, 42 и 123456789."
        result, stats = self.tool.anonymize(text)
        self.assertEqual(result, text)
        self.assertEqual(sum(stats.values()), 0)

    def test_file_round_trip_and_original(self):
        with tempfile.TemporaryDirectory() as directory:
            src = Path(directory) / "in.txt"
            dst = Path(directory) / "out.txt"
            raw = "Почта test@example.com\r\nДата 23.12.2026".encode("utf-8")
            src.write_bytes(raw)
            stats = self.tool.process_file(src, dst)
            self.assertEqual(src.read_bytes(), raw)
            self.assertEqual(dst.read_bytes(), "Почта ***@example.com\r\nДата **.**.****".encode())
            self.assertEqual(sum(stats.values()), 2)

    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            src = Path(directory) / "in.txt"
            dst = Path(directory) / "out.txt"
            src.write_text("test@example.com", encoding="utf-8")
            dst.write_text("не изменять", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                self.tool.process_file(src, dst)
            with self.assertRaises(ValueError):
                self.tool.process_file(src, src)
            self.assertEqual(dst.read_text(encoding="utf-8"), "не изменять")

    def test_cli(self):
        with tempfile.TemporaryDirectory() as directory:
            src = Path(directory) / "in.txt"
            src.write_text("test@example.com", encoding="utf-8")
            messages = io.StringIO()
            with contextlib.redirect_stdout(messages):
                code = main([str(src)])
            self.assertEqual(code, 0)
            self.assertIn("E-mail: 1", messages.getvalue())
            self.assertTrue(src.with_name("in_masked.txt").is_file())
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main([str(src)]), 1)

    def test_missing_input(self):
        with tempfile.TemporaryDirectory() as directory:
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main([str(Path(directory) / "missing.txt")]), 1)


if __name__ == "__main__":
    unittest.main()
