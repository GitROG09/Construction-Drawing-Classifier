import fitz

def extract_text_from_pdf(pdf_path):
    doc = fitz.open(pdf_path)
    full_text = ""
    title_block_text = ""

    for page in doc:
        w = page.rect.width
        h = page.rect.height

        full_text += page.get_text()

        # Extract title block: bottom 25% and rightmost 28%
        bottom = fitz.Rect(0, h * 0.75, w, h)
        right  = fitz.Rect(w * 0.72, 0, w, h)
        title_block_text += page.get_text(clip=bottom)
        title_block_text += page.get_text(clip=right)

    doc.close()
    return full_text, title_block_text