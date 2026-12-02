from pathlib import Path
import argparse
import json
import os
import pickle
import re
import sys
import time
from datetime import datetime

from sklearn.metrics import (
    accuracy_score,
    precision_recall_fscore_support,
    classification_report,
    confusion_matrix,
)

# ensure Unicode output works on Windows terminals
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import numpy as np
import pandas as pd
from dotenv import load_dotenv
from openai import OpenAI
from sklearn.tree import _tree
import requests


# ── Paths ─────────────────────────────────────────────────────────────────────
_HERE     = Path(__file__).resolve().parent          # engine/
_MODELS   = _HERE / "models"
_DATASET  = _HERE / "dataset" / "URL_Dataset_Processed.csv"
_ENV      = _HERE / ".env"
_RESULTS  = _HERE / "results"

MODEL1     = _MODELS / "rf_url_seed1.pkl"
MODEL2     = _MODELS / "rf_url_seed2.pkl"
XTEST_PATH = _MODELS / "X_url_test.csv"
YTEST_PATH = _MODELS / "y_url_test.csv"

# ── Backend / model ───────────────────────────────────────────────────────────
# The endpoint decides which server is reached -- not the API key. Keep these
# two in sync: an OpenAI URL with a local model name (or the reverse) is the
# single most common cause of 401/404 errors here.
BACKEND =  "ollama"          #"ollama"        #  "openai"
if BACKEND == "ollama":
    BASE_URL  = "http://localhost:11434/v1"
    LLM_MODEL = "llama3.1:8b"
else:
    BASE_URL  = "https://api.openai.com/v1"
    LLM_MODEL = "gpt-3.5-turbo"

# ── RAG (optional) ────────────────────────────────────────────────────────────
OLLAMA_URL  = "http://localhost:11434"
EMBED_MODEL = "nomic-embed-text"
COLLECTION  = "malicious_url_train_paths"
_INDEX_DIR  = _HERE / "Part1" / "url_rag_index"

# ── Reproducibility ───────────────────────────────────────────────────────────
RANDOM_SEED = 42

CATEGORIES = ["benign", "phishing", "malware", "defacement"]

SYSTEM_PROMPT = (
    "You are an expert cybersecurity analyst specializing in malicious URL detection and classification. "
    "Your task is to evaluate 2 decision paths extracted from two different Random Forest classifiers analyzing URL features, "
    "each supported by a representative decision path and a stated confidence score. "
    "Your objective is to determine the most likely URL category and identify which decision path provides the most plausible "
    "and reliable explanation based on the extracted feature conditions.\n\n"

    "Begin your response by stating the most likely URL category, starting with "
    "'Most likely URL category: ', choosing exactly from "
    "['benign', 'phishing', 'malware', 'defacement']. "
    "Then specify either 'The most plausible path is from the first random forest' or "
    "'The most plausible path is from the second random forest', depending on which path provides "
    "the more convincing explanation based on its feature conditions, consistency, and stated confidence score. "
    "Provide a clear rationale for your choice.\n\n"

    "Below are the brief definitions for each category.\n\n"

    "Benign: A legitimate URL that does not exhibit characteristics associated with malicious activity. "
    "It typically belongs to a legitimate website or web service and does not appear designed to deceive users, "
    "distribute malware, or manipulate website content. Features may include conventional URL structures, "
    "recognizable domain patterns, and typical URL characteristics. However, these characteristics alone do not "
    "guarantee that a URL is safe.\n\n"

    "Phishing: A malicious URL designed to deceive users into disclosing sensitive information, "
    "such as login credentials, financial information, or personal data, by impersonating a legitimate website "
    "or service. Features may include suspicious domain structures, brand impersonation, unusual subdomains, "
    "misleading URL paths, excessive special characters, and other deceptive URL patterns.\n\n"

    "Malware: A malicious URL associated with distributing, hosting, or facilitating access to malicious software. "
    "Such URLs may lead users to drive-by downloads, malicious executable files, exploit kits, or other harmful content. "
    "Features may include suspicious URL structures, unusual file extensions, encoded strings, suspicious parameters, "
    "and other patterns commonly associated with malware distribution.\n\n"

    "Defacement: A URL associated with a compromised website whose content has been modified without authorization. "
    "Website defacement may involve unauthorized changes to webpages, including the replacement or alteration of "
    "legitimate website content. Features may include suspicious URL paths, unusual directory structures, "
    "or other patterns associated with compromised web resources. However, URL characteristics alone may not "
    "establish whether a website has actually been defaced.\n\n"

    "When evaluating the two decision paths, consider the following:\n"
    "1. Examine the feature conditions in each path and determine whether they support the predicted category.\n"
    "2. Compare the stated confidence scores, but do not automatically select the path with the higher confidence.\n"
    "3. Consider whether the feature conditions form a coherent and meaningful explanation for the classification.\n"
    "4. Identify contradictions, weak evidence, or conditions that do not meaningfully distinguish the URL categories.\n"
    "5. Do not assume that a single feature independently proves malicious intent.\n"
    "6. If both paths provide similarly convincing explanations, acknowledge that their plausibility is comparable.\n\n"

    "Base your assessment strictly on the supplied decision paths, feature conditions, and confidence scores. "
    "Do not invent URL characteristics, feature values, or evidence that was not provided. "
    "Distinguish between model predictions and verified malicious activity. "
    "A classification represents a model-based assessment, not definitive proof that a URL is malicious or safe."
)

# ── Cache ─────────────────────────────────────────────────────────────────────
def cache_paths(args):
    """One cache file per configuration.

    The cache key is the sample index, so a RAG run and a no-RAG run must not
    share a file -- otherwise the second would silently reuse the first's
    answers. Folding model, RAG flag and k into the filename prevents that.
    """
    _RESULTS.mkdir(parents=True, exist_ok=True)
    model_tag = LLM_MODEL.replace(":", "_").replace("/", "_").replace(".", "")
    rag_tag   = f"rag{args.k}" if args.rag else "norag"
    stem      = f"rf_llm_url_{model_tag}_{rag_tag}"
    return _RESULTS / f"{stem}.jsonl", _RESULTS / f"{stem}.meta.json"

def load_cache(path):
    """Return {sample_index: record} for samples already scored."""
    cache = {}
    if path.exists():
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    continue                     # tolerate a truncated last line
                if "index" in rec:
                    cache[str(rec["index"])] = rec
    return cache


def append_result(path, rec):
    """Append one record and flush, so an interrupted run loses nothing."""
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, default=str) + "\n")
        f.flush()

def write_meta(path, args, n_positions):
    """Record the exact conditions that produced this cache file."""
    meta = {
        "written":      datetime.now().isoformat(timespec="seconds"),
        "backend":      BACKEND,
        "base_url":     BASE_URL,
        "llm_model":    LLM_MODEL,
        "random_seed":  RANDOM_SEED,
        "n_requested":  n_positions,
        "rag":          bool(args.rag),
        "k":            args.k if args.rag else None,
        "temperature":  0,
        "rf_url_model1":    str(MODEL1),
        "rf_url_model2":    str(MODEL2),
        "categories":   CATEGORIES,
        "system_prompt": SYSTEM_PROMPT,
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)


# ── Setup ─────────────────────────────────────────────────────────────────────


def load_resources():
    load_dotenv(_ENV, override=True)
    api_key = os.getenv("OPENAI_API_KEY")

    if BACKEND == "openai":
        if not api_key:
            sys.exit("ERROR: OPENAI_API_KEY not found in .env")
        client = OpenAI(api_key=api_key, base_url=BASE_URL)
    else:
        # Ollama ignores the key but the library requires a non-empty string.
        client = OpenAI(api_key="ollama", base_url=BASE_URL)

    print(f"  endpoint: {BASE_URL}   model: {LLM_MODEL}")

    with open(MODEL1, "rb") as f:
        model1 = pickle.load(f)

    with open(MODEL2, "rb") as f:
        model2 = pickle.load(f)

    # Trust the fitted model's feature order
    feature_names = list(model1.feature_names_in_)

    # Load training data if available; otherwise use test data
    _XTRAIN = _MODELS / "X_url_train.csv"

    if _XTRAIN.exists():
        X_bins = pd.read_csv(_XTRAIN, index_col=0)
        bin_source = _XTRAIN.name

    else:
        print("  X_url_train.csv not found.")
        print("  Falling back to X_url_test.csv for quantile calculations.")

        if not XTEST_PATH.exists():
            sys.exit(
                "ERROR: Neither X_url_train.csv nor X_url_test.csv exists."
            )

        X_bins = pd.read_csv(XTEST_PATH, index_col=0)
        bin_source = XTEST_PATH.name + " (fallback)"

    # Ensure correct feature order
    X_bins = X_bins[feature_names]

    # Validate numeric features
    bad = X_bins.select_dtypes(exclude="number").columns.tolist()

    if bad:
        sys.exit(
            f"ERROR: non-numeric feature columns in {bin_source}: {bad}"
        )

    # Calculate quantile thresholds
    q1 = X_bins.quantile(0.25)
    q3 = X_bins.quantile(0.75)

    print(f"  quantile bins from: {bin_source}")

    return client, model1, model2, feature_names, q1, q3


# ── Path extraction ───────────────────────────────────────────────────────────
def categorize(val, feat, q1, q3):
    if val <= q1[feat]:
        return "low"
    elif val > q3[feat]:
        return "high"
    return "medium"


def get_tree(model, tree_index=0):
    """Works for both RandomForestClassifier and a bare DecisionTreeClassifier."""
    if hasattr(model, "estimators_"):
        return model.estimators_[tree_index]
    return model


def extract_path(model, row, feature_names, q1, q3):
    tree = get_tree(model)
    tree_ = tree.tree_
    node_feature = [
        feature_names[i] if i != _tree.TREE_UNDEFINED else None
        for i in tree_.feature
    ]
    x = pd.DataFrame([row.values], columns=feature_names)
    node_ids = tree.decision_path(x.to_numpy()).indices
    steps = []
    for nid in node_ids:
        feat = node_feature[nid]
        if feat is None:
            continue
        level = categorize(row[feat], feat, q1, q3)
        steps.append(f"{feat} is {level}")
    return " -> ".join(steps)


def predict_with_confidence(model, row, feature_names):
    x = pd.DataFrame([row.values], columns=feature_names)
    proba = model.predict_proba(x)[0]
    pred  = model.classes_[np.argmax(proba)]
    conf  = round(float(proba.max()), 4)
    return pred, conf


# ── LLM ───────────────────────────────────────────────────────────────────────
def call_llm(client, pred1, conf1, path1, pred2, conf2, path2, neighbours=None):
    user_content = (
        "Please evaluate the following two different decision paths, each generated by a different "
        "Random Forest classifier analyzing URL features. "
        "Determine the most likely URL category based on the supplied evidence. "
        "Provide reasons for your choice:\n"
        f"Path from first random forest:\n"
        f"Path_Description: {path1}\n"
        f"Prediction result for above path description: {pred1}\n"
        f"Prediction confidence rate for above path description: {conf1}\n"
        f"Path from second random forest:\n"
        f"Path_Description: {path2}\n"
        f"Prediction result for above path description: {pred2}\n"
        f"Prediction confidence rate for above path description: {conf2}"
    )

    if neighbours:
        ctx = "\n".join(
            f"- Similar sample {i+1} (known category: {lbl}): {prose}"
            for i, (prose, lbl) in enumerate(neighbours)
        )
        user_content = (
            "Retrieved similar past URL samples from the reference database:\n"
            f"{ctx}\n\n" + user_content
        )

    for attempt in range(4):
        try:
            response = client.chat.completions.create(
                model=LLM_MODEL,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user",   "content": user_content},
                ],
                temperature=0,
            )
            return response.choices[0].message.content
        except Exception as e:
            if attempt < 3:
                wait = 2 ** attempt          # 1s, 2s, 4s
                print(f"  [API error: {e}. Retrying in {wait}s...]")
                time.sleep(wait)
            else:
                raise


def parse_llm_category(text):
    match = re.search(
        r"Most likely URL category:\s*([A-Za-z]+)",
        text,
        re.IGNORECASE
    )

    print("TEST!")
    print(f'-----------------------{match.group(1)}-------------------')

    if match:
        raw = match.group(1).strip().lower()

        for cat in CATEGORIES:
            if cat.lower() == raw:
                return cat

    return "Unknown"


def verdict_mark(pred, true):
    return "\u2713" if pred == true else "\u2717"


# ── RAG retrieval ─────────────────────────────────────────────────────────────
def ollama_embed(text):
    r = requests.post(f"{OLLAMA_URL}/api/embed",
                      json={"model": EMBED_MODEL, "input": text}, timeout=120)
    if r.status_code == 404:
        r = requests.post(f"{OLLAMA_URL}/api/embeddings",
                          json={"model": EMBED_MODEL, "prompt": text}, timeout=120)
        r.raise_for_status()
        return r.json()["embedding"]
    r.raise_for_status()
    data = r.json()
    return data["embeddings"][0] if "embeddings" in data else data["embedding"]


def retrieve(query_text, k=4):
    import chromadb
    client = chromadb.PersistentClient(path=str(_INDEX_DIR))
    col = client.get_collection(COLLECTION)
    res = col.query(query_embeddings=[ollama_embed(query_text)], n_results=k)
    return [(d, m["label"]) for d, m in zip(res["documents"][0], res["metadatas"][0])]

def print_sample(rec, from_cache=False):
    true_lbl = rec["true"]
    print("\n" + "=" * 52)
    print("Malicious URL Detection Demo")
    if from_cache:
        print("  (replayed from cache -- no API call made)")
    print("=" * 52)
    print(f"  Sample Index : {rec['index']}")
    print(f"  True Label   : {true_lbl}\n")

    print("--- Random Forest 1 ---")
    print(f"  Path      : {rec['path1']}")
    print(f"  Prediction: {rec['rf1']}")
    print(f"  Confidence: {rec['conf1']:.2f}\n")

    print("--- Random Forest 2 ---")
    print(f"  Path      : {rec['path2']}")
    print(f"  Prediction: {rec['rf2']}")
    print(f"  Confidence: {rec['conf2']:.2f}\n")

    if rec.get("neighbours"):
        print(f"--- RAG Retrieval ({len(rec['neighbours'])} similar samples) ---")
        for i, lbl in enumerate(rec["neighbours"], 1):
            print(f"  {i}. known category: {lbl}")
        print()

    tag = f"{LLM_MODEL} + RAG" if rec.get("neighbours") else LLM_MODEL
    print(f"--- LLM Analysis ({tag}) ---")
    print(f"  Predicted URL Category: {rec['llm']}\n")
    print(f"  Reasoning:\n{brief(rec['llm_text'])}\n")

    print("--- Final Verdict ---")
    print(f"  RF1     : {rec['rf1']} {verdict_mark(rec['rf1'], true_lbl)}")
    print(f"  RF2     : {rec['rf2']} {verdict_mark(rec['rf2'], true_lbl)}")
    print(f"  LLM     : {rec['llm']} {verdict_mark(rec['llm'], true_lbl)}")
    print("=" * 52 + "\n")
def brief(text, max_points=2):
    """First line plus the first few numbered rationale points."""
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    out, points = [], 0
    for l in lines:
        if l.lower().startswith("most likely attack category"):
            continue                       # already printed above
        if re.match(r"^\d+\.", l):
            points += 1
            if points > max_points:
                break
        out.append(l)
    return "\n".join("  " + l for l in out)

# ── One sample ────────────────────────────────────────────────────────────────
def run_demo(client, model1, model2, X_test, y_test, q1, q3, position,
             use_rag=False, k=4, verbose=True):
    feature_names = list(X_test.columns)
    row      = X_test.iloc[position]
    idx      = X_test.index[position]
    true_lbl = y_test.iloc[position]

    path1 = extract_path(model1, row, feature_names, q1, q3)
    path2 = extract_path(model2, row, feature_names, q1, q3)
    pred1, conf1 = predict_with_confidence(model1, row, feature_names)
    pred2, conf2 = predict_with_confidence(model2, row, feature_names)

    neighbours = None
    if use_rag:
        try:
            neighbours = retrieve(path1, k)
        except Exception as e:
            print(f"  [RAG unavailable: {e}]  Falling back to no retrieval.")
            neighbours = None

    llm_text = call_llm(client, pred1, conf1, path1, pred2, conf2, path2, neighbours)
    llm_pred = parse_llm_category(llm_text)
    all_correct = (pred1 == true_lbl) and (pred2 == true_lbl) and (llm_pred == true_lbl)

    if verbose:
        print("\n" + "=" * 52)
        print("Malicious URL Detection Demo")
        print("=" * 52)
        print(f"  Sample Index : {idx}")
        print(f"  True Label   : {true_lbl}\n")

        print("--- Random Forest 1 ---")
        print(f"  Path      : {path1}")
        print(f"  Prediction: {pred1}")
        print(f"  Confidence: {conf1:.2f}\n")

        print("--- Random Forest 2 ---")
        print(f"  Path      : {path2}")
        print(f"  Prediction: {pred2}")
        print(f"  Confidence: {conf2:.2f}\n")

        if neighbours:
            print(f"--- RAG Retrieval ({len(neighbours)} similar samples) ---")
            for i, (_, lbl) in enumerate(neighbours):
                print(f"  {i+1}. known category: {lbl}")
            print()

        tag = f"{LLM_MODEL} + RAG" if neighbours else LLM_MODEL
        print(f"--- LLM Analysis ({tag}) ---")
        print(f"  Predicted URL Category: {llm_pred}\n")
        print(f"  Reasoning:\n{brief(llm_text)}\n")

        print("--- Final Verdict ---")
        print(f"  RF1     : {pred1} {verdict_mark(pred1, true_lbl)}")
        print(f"  RF2     : {pred2} {verdict_mark(pred2, true_lbl)}")
        print(f"  LLM     : {llm_pred} {verdict_mark(llm_pred, true_lbl)}")
        print("=" * 52 + "\n")
    
    # Everything needed to re-derive metrics later without re-querying.
    return {
        "index":       str(idx),
        "true":        str(true_lbl),
        "rf1":         str(pred1),
        "rf2":         str(pred2),
        "llm":         llm_pred,
        "conf1":       conf1,
        "conf2":       conf2,
        "rf_agree":    bool(pred1 == pred2),
        "all_correct": bool(all_correct),
        "path1":       path1,
        "path2":       path2,
        "neighbours":  [lbl for _, lbl in neighbours] if neighbours else None,
        "llm_text":    llm_text,
    }


def run_custom_demo(client, model1, model2, custom_df, feature_names, q1, q3, use_rag=False, k=4):
    # Validate that the DataFrame has exactly one row
    if len(custom_df) != 1:
        raise ValueError("Custom DataFrame must contain exactly one row.")

    # Check for missing features
    missing = set(feature_names) - set(custom_df.columns)
    extra = set(custom_df.columns) - set(feature_names)

    if missing:
        raise ValueError(f"Missing features: {sorted(missing)}")

    if extra:
        raise ValueError(f"Unexpected features: {sorted(extra)}")

    # Reorder columns to match the models' expected feature order
    custom_df = custom_df[feature_names].copy()

    # Validate numeric feature values
    if not all(pd.api.types.is_numeric_dtype(dtype)
               for dtype in custom_df.dtypes):
        raise ValueError("All features must be numeric.")

    if custom_df.isna().any().any():
        raise ValueError("Custom DataFrame contains missing values.")

    # Extract the single row
    row = custom_df.iloc[0]

    # Extract decision paths
    path1 = extract_path(model1, row, feature_names, q1, q3)
    path2 = extract_path(model2, row, feature_names, q1, q3)

    # Get predictions and confidence scores
    pred1, conf1 = predict_with_confidence(
        model1, row, feature_names
    )

    pred2, conf2 = predict_with_confidence(
        model2, row, feature_names
    )

    # Optional RAG retrieval
    neighbours = None

    if use_rag:
        try:
            neighbours = retrieve(path1, k)
        except Exception as e:
            print(f"  [RAG unavailable: {e}]")

    # LLM analysis
    llm_text = call_llm(
        client,
        pred1, conf1, path1,
        pred2, conf2, path2,
        neighbours
    )

    llm_pred = parse_llm_category(llm_text)

    # Display results
    print("\n" + "=" * 52)
    print("CUSTOM URL DETECTION")
    print("=" * 52)

    print("\n--- Random Forest 1 ---")
    print(f"  Path: {path1}")
    print(f"  Prediction: {pred1}")
    print(f"  Confidence: {conf1:.2f}")

    print("\n--- Random Forest 2 ---")
    print(f"  Path: {path2}")
    print(f"  Prediction: {pred2}")
    print(f"  Confidence: {conf2:.2f}")

    if neighbours:
        print("\n--- RAG Retrieval ---")
        for i, (_, lbl) in enumerate(neighbours, 1):
            print(f"  {i}. Known category: {lbl}")

    print("\n--- LLM Analysis ---")
    print(f"  Predicted URL Category: {llm_pred}")
    print(f"  Reasoning:\n{brief(llm_text)}")

    print("=" * 52)

    return {
        "rf1": pred1,
        "rf2": pred2,
        "llm": llm_pred,
        "conf1": conf1,
        "conf2": conf2,
        "path1": path1,
        "path2": path2,
        "neighbours": [lbl for _, lbl in neighbours] if neighbours else None,
        "llm_text": llm_text
    }

# ── Metrics ───────────────────────────────────────────────────────────────────
def print_metrics(results, model_name):
    y_true_all = [r["true"] for r in results]

    print("\n" + "=" * 52)
    print("  BASELINE ACCURACY (random forests)")
    print("=" * 52)
    print(f"  RF1 accuracy    : {accuracy_score(y_true_all, [r['rf1'] for r in results]):.6f}")
    print(f"  RF2 accuracy    : {accuracy_score(y_true_all, [r['rf2'] for r in results]):.6f}")
    print(f"  RFs agreed      : {sum(r['rf_agree'] for r in results)}/{len(results)}")
    print("=" * 52)

    valid = [(r["true"], r["llm"]) for r in results if r["llm"] in CATEGORIES]
    if not valid:
        print("\n  No valid LLM predictions to score.\n")
        return
    y_true, y_llm = zip(*valid)

    acc = accuracy_score(y_true, y_llm)
    prec, rec, f1, _ = precision_recall_fscore_support(
        y_true, y_llm, average="macro", labels=CATEGORIES, zero_division=0
    )

    print("\n" + "=" * 52)
    print(f"  EVALUATION METRICS \u2014 {model_name}")
    print("=" * 52)
    print(f"  Samples scored  : {len(y_true)}")
    print(f"  Unparsable      : {len(results) - len(valid)}")
    print(f"  Accuracy        : {acc:.6f}")
    print(f"  Precision(macro): {prec:.6f}")
    print(f"  Recall   (macro): {rec:.6f}")
    print(f"  F1-score (macro): {f1:.6f}")
    print("\n  Per-class breakdown:")
    print(classification_report(y_true, y_llm, labels=CATEGORIES, zero_division=0))
    print("  Confusion matrix (rows=true, cols=pred):")
    print(f"  Labels: {CATEGORIES}")
    print(confusion_matrix(y_true, y_llm, labels=CATEGORIES))
    print("=" * 52)

    # The number that actually shows whether the LLM adds anything: when both
    # forests already agree, the LLM is mostly echoing them, so overall
    # accuracy hides its real contribution.
    disagree = [r for r in results if not r["rf_agree"] and r["llm"] in CATEGORIES]
    if disagree:
        d_acc = sum(r["llm"] == r["true"] for r in disagree) / len(disagree)
        print(f"\n  LLM accuracy where the forests disagreed: {d_acc:.6f}  (n={len(disagree)})")
    else:
        print("\n  The forests agreed on every scored sample -- "
              "the LLM had nothing to arbitrate.")
    print()

# ── Main ──────────────────────────────────────────────────────────────────────
def main():

    parser = argparse.ArgumentParser(
        description="Custom URL Detection Demo"
    )

    parser.add_argument("--rag", action="store_true")
    parser.add_argument("--k", type=int, default=4)

    args = parser.parse_args()

    print("Loading models and resources...")

    client, model1, model2, feature_names, q1, q3 = load_resources()

    # Your custom URL feature example
    custom_df = pd.DataFrame([
        {
            'url_length': 23, 'hostname_length': 6, 'path_length': 16, 'num_subdirectories': 3, 'num_digits': 0, 
            'num_letters': 17, 'num_special_chars': 6, 'num_dots': 2, 'num_hyphens': 0, 'num_underscores': 0, 'num_at': 0, 
            'num_question': 0, 'num_equal': 0, 'num_percent': 0, 'num_tokens': 4, 'avg_token_length': np.float64(4.5), 
            'longest_token_length': 6, 'has_login': 0, 'has_verify': 0, 'has_update': 0, 'has_secure': 0, 'has_account': 0, 
            'has_bank': 0, 'has_paypal': 0, 'has_signin': 0, 'has_free': 0, 'has_bonus': 0, 'has_ip_address': 0, 'has_https': 1, 
            'tld_length': 4, 'num_subdomains': 1, 'url_entropy': 3.642489673166126
        }
    ])

    result = run_custom_demo(
        client,
        model1,
        model2,
        custom_df,
        feature_names,
        q1,
        q3,
        use_rag=args.rag,
        k=args.k
    )

    return result


if __name__ == "__main__":
    main()
