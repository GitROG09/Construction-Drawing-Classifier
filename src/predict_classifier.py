import os
import pickle

import pandas as pd

from extract_text import extract_text_from_pdf
from dataset_loader import (extract_sheet_code, get_keyword_score_string,
                            clean_text, KEYWORDS, FILENAME_KEYWORDS)

TEST_FOLDER = "dataset/Data to be Classified and Redacted"
HARD_KEYWORD_THRESHOLD = 4
CONFIDENCE_THRESHOLD = 0.55


def hard_rule_classify(filename, text, title_text):
    """Returns (class, reason) if a hard rule fires, else (None, None)."""
    name_lower = filename.lower()
    for word, cls in FILENAME_KEYWORDS.items():
        if word in name_lower:
            return cls, f"filename_word:{word}"

    combined = (text + " " + title_text * 3).lower()
    scores = {cls: sum(combined.count(w) for w in words)
              for cls, words in KEYWORDS.items()}
    best_cls = max(scores, key=scores.get)
    best_score = scores[best_cls]
    second = sorted(scores.values(), reverse=True)[1]
    if best_score >= HARD_KEYWORD_THRESHOLD and best_score >= second * 2:
        return best_cls, f"keyword_dominance:{best_score}"
    return None, None


def keyword_vote(text, title_text):
    combined = (text + " " + title_text * 3).lower()
    scores = {cls: sum(combined.count(w) for w in words)
              for cls, words in KEYWORDS.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else None


def classify_pdf(path, filename, vectorizer, model):
    """Classify a PDF using the same rules and model as the batch script."""
    full_text, title_text = extract_text_from_pdf(path)
    full_text = clean_text(full_text)
    title_text = clean_text(title_text)
    sheet_code, sheet_class = extract_sheet_code(filename, full_text)
    keyword_boost = get_keyword_score_string(full_text, title_text)

    hard_class, hard_reason = hard_rule_classify(filename, full_text, title_text)
    if hard_class:
        return {
            "filename": filename,
            "predicted_class": hard_class,
            "confidence": 0.99,
            "method": f"hard_rule:{hard_reason}",
        }

    combined_input = (
        filename + " " + sheet_code + " " + sheet_class + " " +
        title_text + " " + title_text + " " + title_text + " " +
        keyword_boost + " " + full_text
    )
    vec = vectorizer.transform([combined_input])
    pred = model.predict(vec)[0]
    prob = model.predict_proba(vec).max()
    final_class = pred
    method = "ml"
    if prob < CONFIDENCE_THRESHOLD:
        if sheet_class:
            final_class = sheet_class
            method = f"sheet_code:{sheet_code}"
        else:
            kw = keyword_vote(full_text, title_text)
            if kw:
                final_class = kw
                method = "keyword_fallback"

    return {
        "filename": filename,
        "predicted_class": final_class,
        "confidence": round(float(prob), 3),
        "method": method,
    }


def load_model(model_dir="models"):
    with open(os.path.join(model_dir, "vectorizer.pkl"), "rb") as f:
        vectorizer = pickle.load(f)
    with open(os.path.join(model_dir, "classifier.pkl"), "rb") as f:
        model = pickle.load(f)
    return vectorizer, model


def main():
    vectorizer, model = load_model()
    results = []
    for file in sorted(os.listdir(TEST_FOLDER)):
        if not file.endswith(".pdf"):
            continue
        try:
            result = classify_pdf(os.path.join(TEST_FOLDER, file), file, vectorizer, model)
        except Exception as e:
            print(f"ERROR {file}: {e}")
            continue
        results.append(result)
        print(f"{file:55s} -> {result['predicted_class']:20s} "
              f"({result['confidence']}) [{result['method']}]")

    pd.DataFrame(results).to_csv("outputs/predictions.csv", index=False)
    print(f"\nDone. {len(results)} predictions saved.")


if __name__ == "__main__":
    main()
