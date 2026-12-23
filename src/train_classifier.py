import pickle
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.svm import LinearSVC
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, classification_report
from sklearn.calibration import CalibratedClassifierCV
from sklearn.model_selection import StratifiedKFold, cross_val_score
from dataset_loader import load_training_data

print("Loading dataset...")
df = load_training_data()

# Fuse: filename + sheet code + title block (3x weight) + keyword boosts + full text
X = (
    df["filename"] + " " +
    df["sheet_code"] + " " +
    df["sheet_class"] + " " +          # e.g. "Electrical" injected directly
    df["title_text"] + " " +           # title block once more
    df["title_text"] + " " +           # triple-weighted
    df["title_text"] + " " +
    df["keyword_boost"] + " " +        # keyword hits as repeated tokens
    df["text"]
)
y = df["label"]

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y
)

print("Vectorizing text...")
vectorizer = TfidfVectorizer(
    stop_words="english",
    max_features=50000,
    ngram_range=(1, 3),   # trigrams catch "fire alarm plan", "floor plan elevation"
    min_df=1,             # keep rare discriminative terms (small dataset)
    sublinear_tf=True,    # log-scaling reduces dominance of high-freq terms
)

X_train_vec = vectorizer.fit_transform(X_train)
X_test_vec  = vectorizer.transform(X_test)

print("Training classifier...")
svm = LinearSVC(C=3.0, max_iter=3000)
model = CalibratedClassifierCV(svm, cv=3)
model.fit(X_train_vec, y_train)

y_pred = model.predict(X_test_vec)
print("\nAccuracy:", accuracy_score(y_test, y_pred))
print(classification_report(y_test, y_pred))

kf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
scores = cross_val_score(model, X_train_vec, y_train, cv=kf, scoring='f1_macro')
print(f"CV F1: {scores.mean():.3f} ± {scores.std():.3f}")

with open("models/vectorizer.pkl", "wb") as f:
    pickle.dump(vectorizer, f)
with open("models/classifier.pkl", "wb") as f:
    pickle.dump(model, f)
print("Model saved!")