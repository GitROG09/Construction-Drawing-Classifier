import os
import re
import pandas as pd
from extract_text import extract_text_from_pdf

DATASET_PATH = "dataset"
CLASSES = ["Architectural", "Structural", "Mechanical",
           "Plumbing", "Electrical", "Fire Protection"]

SHEET_CODE_MAP = {
    "FA": "Fire Protection", "FP": "Fire Protection", "FS": "Fire Protection",
    "A":  "Architectural",   "S":  "Structural",
    "M":  "Mechanical",      "P":  "Plumbing",       "E":  "Electrical",
}

KEYWORDS = {
    "Architectural":   ["floor plan","elevation","section","ceiling","room","facade",
                        "finish","door schedule","window","partition","stair","roof plan",
                        "reflected ceiling", "interior elevation"],
    "Structural":      ["beam","column","footing","rebar","slab","shear wall",
                        "foundation","reinforcement","truss","concrete","steel","load",
                        "load bearing", "pile", "grade beam", "moment frame", "shear tab",
                        "structural engineer", "se stamp", "lateral", "seismic", "gravity load"],
    "Mechanical":      ["hvac","duct","ahu","diffuser","return air","exhaust",
                        "ventilation","cooling","chiller","fan coil","damper","vav"],
    "Plumbing":        ["drain","waste","vent","fixture","water supply","sanitary",
                        "pipe","valve","riser","grease trap","cleanout","lavatory"],
    "Electrical":      ["panel","circuit","conduit","breaker","lighting plan","outlet",
                        "feeder","switchboard","transformer","bus duct","receptacle","volt",
                        "ampere", "wiring", "load schedule", "one line", "single line",
                        "distribution board", "mcb", "mccb", "earthing", "grounding"],
    "Fire Protection": ["sprinkler","fire alarm","hydrant","suppression","standpipe",
                        "smoke detector","fire pump","deluge","halon","nozzle","tamper"],
}

# Full words in filename that guarantee a class
FILENAME_KEYWORDS = {
    "electrical":      "Electrical",
    "mechanical":      "Mechanical",
    "plumbing":        "Plumbing",
    "structural":      "Structural",
    "architectural":   "Architectural",
    "fire alarm":      "Fire Protection",
    "fire protection": "Fire Protection",
    "sprinkler":       "Fire Protection",
    "hvac":            "Mechanical",
    "drainage":        "Plumbing",
    "sanitary":        "Plumbing",
}

def extract_sheet_code(filename, text):
    name = filename.lower()
    combined = filename + " " + text[:800]

    # 1. Full word match in filename (highest confidence)
    for word, cls in FILENAME_KEYWORDS.items():
        if word in name:
            return word.upper()[:3], cls

    # 2. Two-letter prefix codes (FA, FP, FS)
    match = re.search(r'\b(FA|FP|FS)[- _]?\d{0,4}\b', combined, re.I)
    if match:
        code = match.group(1).upper()
        return code, SHEET_CODE_MAP.get(code, "")

    # 3. Single-letter prefix — now allows 0-4 digits (catches m-Rinker, p14, E4.1)
    match = re.search(r'\b([ASMPE])[- _]?\d{0,4}\b', combined, re.I)
    if match:
        code = match.group(1).upper()
        return code, SHEET_CODE_MAP.get(code, "")

    return "", ""

def get_keyword_score_string(text, title_text):
    """Returns a string of repeated keyword hits — injected into TF-IDF input."""
    combined = (text + " " + title_text * 3).lower()
    boosts = []
    for cls, words in KEYWORDS.items():
        cls_token = cls.lower().replace(" ", "_")
        for word in words:
            count = combined.count(word)
            if count > 0:
                # Repeat the class token proportional to keyword hits
                boosts.extend([cls_token] * count * 2)
    return " ".join(boosts)

def clean_text(text):
    text = text.lower()
    text = re.sub(r'\n', ' ', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()

def load_training_data():
    data = []
    for label in CLASSES:
        folder_path = os.path.join(DATASET_PATH, label)
        if not os.path.exists(folder_path):
            continue
        for file in os.listdir(folder_path):
            if not file.endswith(".pdf"):
                continue
            pdf_path = os.path.join(folder_path, file)
            try:
                full_text, title_text = extract_text_from_pdf(pdf_path)
                full_text  = clean_text(full_text)
                title_text = clean_text(title_text)
                sheet_code, sheet_class = extract_sheet_code(file, full_text)
                keyword_boost = get_keyword_score_string(full_text, title_text)

                data.append({
                    "filename":     file,
                    "sheet_code":   sheet_code,
                    "sheet_class":  sheet_class,   # direct class hint
                    "text":         full_text,
                    "title_text":   title_text,
                    "keyword_boost": keyword_boost,
                    "label":        label
                })
            except Exception as e:
                print(f"Error reading {file}: {e}")
    return pd.DataFrame(data)