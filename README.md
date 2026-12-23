# Planroom

### Construction drawing classification & redaction

Planroom helps teams organize construction drawing PDFs and prepare copies for
review. Upload drawings through a local web interface, classify them by
engineering discipline, and generate redacted PDFs from the same workspace.

The original project was built in **6 hours** for the **vConstruct AIML
Hackathon**.

> **Human review is essential.** Redaction is pattern-based and can miss
> sensitive information or affect nearby content. Inspect every output PDF,
> including its images and selectable text, before sharing it.

---

## What you can do

| Workflow | What it does | Output |
| --- | --- | --- |
| **Classify** | Suggests one of six engineering disciplines using filename rules, drawing text, and a trained model. | On-screen results and downloadable CSV |
| **Redact** | Searches for selected sensitive-text patterns and applies PDF redactions. | Individually downloadable PDFs |
| **Batch process** | Runs either or both workflows on a queue of uploaded PDFs. | Per-file status and results |
| **Train** | Trains and evaluates a classifier using the labeled dataset. | Saved model and vectorizer |

The six disciplines are **Architectural**, **Structural**, **Mechanical**,
**Plumbing**, **Electrical**, and **Fire Protection**.

## Quick start

### 1. Install dependencies

Open a terminal in the project root and run:

```powershell
python -m pip install -r requirements.txt
```

The supplied model was saved with scikit-learn 1.8.0, which is pinned in the
requirements. If you train a new model with a different version, use a matching
environment to load it.

### 2. Start the interface

```powershell
python app.py
```

Open **http://127.0.0.1:5000** in your browser. The application runs on your
own machine using Flask's development server; it is not intended for public
network deployment.

### 3. Process your drawings

1. Add one or more PDFs by browsing or dragging them into the upload area.
2. Select **Classify drawings**, **Redact sensitive info**, or both.
3. Choose **Process documents** and follow each file's status in the queue.
4. Export classification results as CSV or download redacted PDFs individually.
5. **Inspect every redacted PDF before sharing.**

The interface accepts PDFs up to **49 MB each**. Files are processed one at a
time. Uploaded files are stored in a temporary directory while being processed
and normally removed afterward. Results and download links remain in the
browser only until the page is refreshed or closed. The web interface does not
overwrite the batch outputs in `outputs/`.

## How it works

### Classification

```text
PDF
 │
 ├── Extract page text and title-block text
 │
 ├── Apply filename and strong keyword rules ──► Rule-based result
 │
 └── Otherwise: TF-IDF + calibrated LinearSVC
          │
          └── If confidence is below 0.55:
              try a sheet-code or keyword fallback
```

The model's input combines the filename, detected sheet-code clues, repeated
title-block text, keyword boosts, and full extracted text. The classifier
extracts title-block text from the bottom 25% and rightmost 28% of each page.

The CSV includes the filename, predicted class, confidence, and method.
Interpret confidence alongside the method:

- **`ml`**: the model's highest predicted probability.
- **`hard_rule:...`**: `0.99` is an assigned value, not a measured probability.
- **Fallback methods**: the score belongs to the original model prediction,
  which may differ from the final class.

### Redaction

The redaction workflow looks for patterns such as emails, websites, phone
numbers, names, companies, addresses, and project identifiers. Most patterns are
searched in the **rightmost 20%** of each page; email, website, and phone
patterns are also searched across the page. Matching text is located in the
PDF and redaction annotations are applied.

**Important limitations:**

- Detection relies on extractable PDF text and regular expressions; it does not
  perform OCR. Scanned and image-only content may not be detected.
- Sensitive information outside the searched regions, or in an unexpected
  format, may be missed. Existing safety filters can also exclude matches,
  including some numeric-only phone numbers and project IDs.
- Matches can include unrelated content, and redactions can affect nearby
  text or graphics. Review the rendered pages **and** selectable text before
  releasing a document.
- The command-line redaction script prints detected text to the console. Avoid
  sharing those logs if they contain sensitive information.

## Command-line workflows

Run these commands from the **project root**. The batch scripts use paths
relative to the current working directory.

### Train the classifier

```powershell
python src/train_classifier.py
```

Training reads labeled PDFs from the discipline folders in `dataset/`, reports
holdout accuracy and a classification report, and writes the model and
vectorizer to `models/`. **This overwrites the existing model files.**

### Classify the test folder

```powershell
python src/predict_classifier.py
```

Reads PDFs from `dataset/Data to be Classified and Redacted/` and writes
`outputs/predictions.csv`, replacing any existing file at that path.

### Redact the test folder

```powershell
python src/run_redaction.py
```

Reads PDFs from the same test folder and writes redacted copies to
`outputs/redacted_pdfs/`. Existing output files with the same names may be
overwritten.

### Redact one PDF

```powershell
python src/redact_sensitive.py "path\to\input.pdf" "path\to\output.pdf"
```

## Project structure

```text
├── app.py                         # Local Flask application
├── templates/
│   └── index.html                 # Web interface
├── static/
│   ├── app.js                     # Upload queue and browser interactions
│   └── style.css                  # Interface styling
├── src/
│   ├── extract_text.py            # PDF text and title-block extraction
│   ├── dataset_loader.py          # Training data and classification features
│   ├── train_classifier.py        # Model training and evaluation
│   ├── predict_classifier.py      # Classification rules and batch runner
│   ├── redact_sensitive.py        # Sensitive-text detection and redaction
│   └── run_redaction.py           # Batch redaction runner
├── dataset/                       # Labeled and unlabeled drawing PDFs
├── models/                        # Saved classifier and TF-IDF vectorizer
├── outputs/                       # Batch predictions and redacted PDFs
├── tests/
│   └── test_app.py                # Web workflow tests
└── requirements.txt
```

## Run the tests

```powershell
python -m unittest discover -s tests -v
```

The focused tests exercise the web endpoint, classification paths, input
validation, and a redacted PDF download.

## Technology

- **Web interface:** Flask, HTML, CSS, and JavaScript
- **PDF processing:** PyMuPDF
- **Classification:** scikit-learn, TF-IDF, and calibrated LinearSVC
- **Data handling:** pandas

> **Model safety:** The saved model and vectorizer are Python pickle files.
> Loading an untrusted pickle can execute code. Only use model files from a
> trusted source.

---

Built for the **vConstruct AIML Hackathon**.
