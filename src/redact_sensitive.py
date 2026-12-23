import re
import fitz

SENSITIVE_PATTERNS = {

    "email": r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}",

    "website": r"(?:https?://|www\.)[A-Za-z0-9.\-]+\.[A-Za-z]{2,}(?:/[^\s]*)?",

    # Fixed: matches 703-691-3311, (540) 265-4444, +1 703 691 3311, Fax 703-691-3316
    "phone": (
        r"(?<!\d)"                          # not preceded by digit
        r"(?:\+?1[\s\-.]?)?"               # optional country code
        r"\(?\d{3}\)?[\s\-.]"              # area code
        r"\d{3}[\s\-.]"                    # exchange
        r"\d{4}"                            # number
        r"(?!\d)"                           # not followed by digit
    ),

    # Fixed: catches 2024-0030, PROJECT NO: 2024-003
    "project_number": (
        r"(?:"
        r"(?:PROJECT|JOB|PROJ\.?|CONTRACT|DOC|DWG)\s*"
        r"(?:NO\.?|NUMBER|NUM\.?)?\s*[:#\-]?\s*[\w\-]{3,20}"
        r"|"
        r"\b\d{4}[\-]\d{3,6}\b"            # bare format like 2024-0030
        r")"
    ),

    # Person names after role labels
    "named_person": (
        r"(?:Drawn\s*[Bb]y|Checked\s*[Bb]y|Approved\s*[Bb]y|Designed\s*[Bb]y"
        r"|Prepared\s*[Bb]y|CAD\s*[Dd]rawing|Engineer\s*of\s*[Rr]ecord"
        r"|[Pp]roject\s*[Mm]anager|[Cc]onsultant|[Dd]esigner)\s*[:\-]?\s*"
        r"([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)+)"
    ),

    "credentialed_name": (
        r"[A-Z][a-z]+(?:\s+[A-Z][a-z]+)+\s*,?\s*"
        r"(?:P\.?E\.?|R\.?A\.?|AIA|AICP|SE|LEED)\b"
    ),

    # Fixed: now catches "ASCENT ENGINEERING GROUP" (all caps firms)
    "company": (
        r"(?:[A-Z][A-Za-z&\s]{2,40}|[A-Z]{2,}\s+[A-Z]{2,}(?:\s+[A-Z]{2,})*)"
        r"\s*"
        r"(?:Inc\.?|LLC|Ltd\.?|Corp\.?|LLP|P\.C\."
        r"|Associates|Group|Partners"
        r"|Engineers|Engineering"
        r"|Architects|Architecture"
        r"|Consultants|Consulting|Services|Solutions)\b"
    ),

    # Fixed: catches "10521 Rosehaven Street, Suite 200" and "5228 VALLEYPOINTE PKWY"
    "address": (
        r"\d{1,6}\s+"
        r"[A-Z][A-Za-z\s]{3,40}"
        r"(?:Street|St|Avenue|Ave|Road|Rd|Drive|Dr|Pkwy|Parkway"
        r"|Boulevard|Blvd|Lane|Ln|Way|Court|Ct|Place|Pl|Suite|Ste)"
        r"\.?(?:\s*,?\s*(?:Suite|Ste|Unit|Apt|#)\s*\w+)?"
    ),

    # City, State ZIP — catches "Fairfax, VA 22030", "ROANOKE, VIRGINIA 24019"
    "city_state_zip": (
        r"[A-Z][A-Za-z\s]{2,20},?\s+"
        r"(?:AL|AK|AZ|AR|CA|CO|CT|DE|FL|GA|HI|ID|IL|IN|IA|KS|KY|LA|ME|MD|MA"
        r"|MI|MN|MS|MO|MT|NE|NV|NH|NJ|NM|NY|NC|ND|OH|OK|OR|PA|RI|SC|SD|TN"
        r"|TX|UT|VT|VA|WA|WV|WI|WY"
        r"|Alabama|Alaska|Arizona|Arkansas|California|Colorado|Connecticut"
        r"|Virginia|Maryland|Florida|Georgia|Texas|NewYork)\s*"
        r"\d{5}(?:-\d{4})?"
    ),
}

WHITELIST = {
    "back elevation", "front elevation", "left side elevation",
    "right side elevation", "north elevation", "south elevation",
    "east elevation", "west elevation", "section", "detail",
    "floor plan", "site plan", "roof plan", "reflected ceiling plan",
    "foundation plan", "demolition plan", "building section",
    "not to scale", "drawing title", "sheet number", "project name",
    "scale", "date", "revision", "number", "title", "name",
    "north", "south", "east", "west", "cad drawing",
    "ground floor plan", "first floor plan", "second floor plan",
    "architectural floor plans", "elevations",
}


def is_safe(word: str) -> bool:
    w = word.lower().strip()
    if w in WHITELIST:
        return True
    if re.fullmatch(r"[a-zA-Z]{1,2}\d{0,2}", w):
        return True
    if re.fullmatch(r"[\d\s./\-'\"]+", w):
        return True
    if len(w) <= 3:
        return True
    return False


def get_title_block_rect(page):
    """Rightmost 20% of the page = title block strip."""
    w = page.rect.width
    h = page.rect.height
    return fitz.Rect(w * 0.80, 0, w, h)


def find_sensitive_words(text: str) -> list:
    found = []
    for key, pattern in SENSITIVE_PATTERNS.items():
        matches = re.findall(pattern, text, re.IGNORECASE | re.MULTILINE)
        for m in matches:
            word = m[-1].strip() if isinstance(m, tuple) else m.strip()
            if word and len(word) > 3 and not is_safe(word):
                found.append(word)
    return list(set(found))


def redact_pdf(input_pdf: str, output_pdf: str, verbose: bool = True):
    doc = fitz.open(input_pdf)
    total_redactions = 0

    for page in doc:
        tb_rect = get_title_block_rect(page)

        # ── Collect sensitive words from title block text only ────────────
        title_text = page.get_text(clip=tb_rect)
        sensitive_words = find_sensitive_words(title_text)

        # ── Emails/phones/websites can appear anywhere on the page ────────
        full_text = page.get_text()
        for key in ("email", "website", "phone"):
            matches = re.findall(
                SENSITIVE_PATTERNS[key], full_text, re.IGNORECASE
            )
            for m in matches:
                word = m.strip() if isinstance(m, str) else m[0].strip()
                if word and len(word) > 3 and not is_safe(word):
                    sensitive_words.append(word)

        sensitive_words = list(set(sensitive_words))

        if not sensitive_words:
            continue

        if verbose:
            print(f"  Page {page.number + 1} — found {len(sensitive_words)} sensitive item(s):")
            for w in sensitive_words:
                print(f"    • {w}")

        # ── KEY FIX: only redact hits that fall INSIDE the title block ────
        for word in sensitive_words:
            all_hits = page.search_for(word)
            for rect in all_hits:
                # Only apply the black box if the hit is inside title block
                if rect.intersects(tb_rect):
                    expanded = fitz.Rect(
                        rect.x0 - 2, rect.y0 - 2,
                        rect.x1 + 2, rect.y1 + 2
                    )
                    page.add_redact_annot(expanded, fill=(0, 0, 0))
                    total_redactions += 1
                # Emails/phones/websites: redact anywhere on the page
                elif word in [
                    w for w in sensitive_words
                    if re.fullmatch(
                        SENSITIVE_PATTERNS["email"]
                        + "|" + SENSITIVE_PATTERNS["website"]
                        + "|" + SENSITIVE_PATTERNS["phone"],
                        w, re.I
                    )
                ]:
                    expanded = fitz.Rect(
                        rect.x0 - 2, rect.y0 - 2,
                        rect.x1 + 2, rect.y1 + 2
                    )
                    page.add_redact_annot(expanded, fill=(0, 0, 0))
                    total_redactions += 1

        page.apply_redactions()

    doc.save(output_pdf)
    doc.close()
    if verbose:
        print(f"  Total: {total_redactions} redaction(s) saved → {output_pdf}\n")


if __name__ == "__main__":
    import sys
    if len(sys.argv) == 3:
        redact_pdf(sys.argv[1], sys.argv[2])
    else:
        print("Usage: python redact_sensitive.py input.pdf output.pdf")