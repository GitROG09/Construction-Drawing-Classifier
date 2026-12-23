import os
from redact_sensitive import redact_pdf

INPUT_FOLDER  = "dataset/Data to be Classified and Redacted"
OUTPUT_FOLDER = "outputs/redacted_pdfs"

os.makedirs(OUTPUT_FOLDER, exist_ok=True)

pdf_files = [f for f in os.listdir(INPUT_FOLDER) if f.endswith(".pdf")]
print(f"Found {len(pdf_files)} PDFs to redact...\n")

for file in pdf_files:
    input_path  = os.path.join(INPUT_FOLDER, file)
    output_path = os.path.join(OUTPUT_FOLDER, file.replace(".pdf", "_redacted.pdf"))
    print(f"Processing: {file}")
    try:
        redact_pdf(input_path, output_path)
    except Exception as e:
        print(f"  ERROR: {e}")

print(f"\nDone! Redacted PDFs saved to: {OUTPUT_FOLDER}")