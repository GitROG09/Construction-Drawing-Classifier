"""Local web interface for construction drawing classification and redaction."""

import io
import sys
import tempfile
from pathlib import Path

import fitz
from flask import Flask, jsonify, render_template, request, send_file
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.utils import secure_filename

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from predict_classifier import classify_pdf, load_model
from redact_sensitive import redact_pdf

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024


@app.get("/")
def index():
    return render_template("index.html")


@app.errorhandler(RequestEntityTooLarge)
def file_too_large(_error):
    return jsonify(error="The file is too large. The maximum upload size is 50 MB."), 413


@app.post("/api/process")
def process_pdf():
    upload = request.files.get("file")
    action = request.form.get("action")
    if not upload or not upload.filename:
        return jsonify(error="Choose a PDF file first."), 400
    original_name = upload.filename.replace("\\", "/").rsplit("/", 1)[-1]
    filename = secure_filename(original_name)
    if not filename or not original_name.lower().endswith(".pdf"):
        return jsonify(error="Only PDF files are supported."), 400
    if action not in ("classify", "redact"):
        return jsonify(error="Choose a valid processing action."), 400

    try:
        with tempfile.TemporaryDirectory(prefix="plan-review-") as directory:
            input_path = Path(directory) / "input.pdf"
            upload.save(input_path)
            try:
                with fitz.open(input_path) as document:
                    if document.needs_pass:
                        return jsonify(error="Password-protected PDFs are not supported."), 400
                    if document.page_count == 0:
                        return jsonify(error="The PDF has no pages."), 400
            except (fitz.FileDataError, fitz.EmptyFileError):
                return jsonify(error="This file is not a readable PDF."), 400

            if action == "classify":
                vectorizer, model = load_model(ROOT / "models")
                return jsonify(classify_pdf(str(input_path), original_name, vectorizer, model))

            output_path = Path(directory) / "redacted.pdf"
            redact_pdf(str(input_path), str(output_path), verbose=False)
            output = io.BytesIO(output_path.read_bytes())
            return send_file(
                output,
                mimetype="application/pdf",
                as_attachment=True,
                download_name=f"{Path(filename).stem}_redacted.pdf",
            )
    except Exception:
        app.logger.exception("PDF processing failed for action %s", action)
        return jsonify(error="Processing failed. Check the server console for details."), 500


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
