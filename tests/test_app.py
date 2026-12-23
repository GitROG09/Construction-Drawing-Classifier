import io
import unittest

import fitz

from app import app


def make_pdf(text=""):
    doc = fitz.open()
    page = doc.new_page(width=600, height=800)
    if text:
        page.insert_text((20, 50), text)
    data = doc.tobytes()
    doc.close()
    return data


class WebInterfaceTests(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        self.client = app.test_client()

    def post_pdf(self, content, filename, action):
        return self.client.post(
            "/api/process",
            data={"file": (io.BytesIO(content), filename), "action": action},
            content_type="multipart/form-data",
        )

    def test_home_and_invalid_input(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.post_pdf(b"bad", "file.pdf", "classify").status_code, 400)
        self.assertEqual(self.post_pdf(make_pdf(), "file.txt", "classify").status_code, 400)
        self.assertEqual(self.post_pdf(make_pdf(), "file.pdf", "unknown").status_code, 400)

    def test_classification_preserves_filename_words(self):
        response = self.post_pdf(make_pdf(), "fire alarm plan.pdf", "classify")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["predicted_class"], "Fire Protection")
        self.assertEqual(response.json["method"], "hard_rule:filename_word:fire alarm")

    def test_classification_model_path(self):
        response = self.post_pdf(make_pdf("drawing"), "123.pdf", "classify")
        self.assertEqual(response.status_code, 200)
        self.assertIn("predicted_class", response.json)
        self.assertIn("confidence", response.json)

    def test_redacted_pdf_is_downloadable(self):
        response = self.post_pdf(make_pdf("test@example.com"), "drawing.pdf", "redact")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "application/pdf")
        with fitz.open(stream=response.data, filetype="pdf") as doc:
            self.assertNotIn("test@example.com", doc[0].get_text())


if __name__ == "__main__":
    unittest.main()
