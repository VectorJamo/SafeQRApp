"""Lexical URL feature extraction for the SafeQR malicious-URL classifier.

The SAME code path is used to build the training CSV and to featurize a URL at
prediction time, so a URL typed by a user is described exactly the way the
training URLs were.

Why URLs are canonicalized first
--------------------------------
The raw dataset (dataset/raw_url_data/MUD_malicious_urls_2026_V2.csv) was
assembled from several sources whose *formatting* differs per class:

  * scheme   -- defacement URLs are 100% "http://", benign ones are ~92% bare,
  * "www."   -- removed from every URL in the dataset,
  * trailing "/" -- far more common on benign bare domains than on phishing.

A model trained on the raw strings learns those formatting quirks instead of
anything about maliciousness, so "https://www.google.com/" (scheme + www +
trailing slash) looked malicious. canonicalize_url() strips all three, and no
feature looks at the scheme (the old `has_https` feature was dropped).

Usage
-----
    python processing/feature_extractor.py            # prompt for a URL, print its features
    python processing/feature_extractor.py --url URL  # same, non-interactive
    python processing/feature_extractor.py --build    # rebuild dataset/URL_Dataset_Processed.csv
"""

from pathlib import Path
import argparse
import math
import re
from collections import Counter

import numpy as np
import pandas as pd

_HERE = Path(__file__).resolve().parent            # engine/processing
_DATASET_DIR = _HERE.parent / "dataset"
RAW_DATASET = _DATASET_DIR / "raw_url_data" / "MUD_malicious_urls_2026_V2.csv"
PROCESSED_DATASET = _DATASET_DIR / "URL_Dataset_Processed.csv"

# ── Canonicalization ──────────────────────────────────────────────────────────
_SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.\-]*://")
_WWW_RE = re.compile(r"^www\d{0,3}\.", re.IGNORECASE)
_PORT_RE = re.compile(r":(\d{1,5})$")
_IPV4_RE = re.compile(r"^\d{1,3}(\.\d{1,3}){3}$")
_HEX_IP_RE = re.compile(r"^0x[0-9a-f]+(\.0x[0-9a-f]+){0,3}$", re.IGNORECASE)
_TOKEN_SPLIT_RE = re.compile(r"[./?=&\-_]")
_NON_ALNUM_RE = re.compile(r"[^a-zA-Z0-9]")

# Path endings typical of malware droppers / IoT botnet payloads.
_EXECUTABLE_EXT_RE = re.compile(
    r"\.(exe|apk|bin|sh|jar|dll|scr|msi|bat|cmd|ps1|vbs|zip|rar|7z|"
    r"arm\d*|mips|mpsl|x86|x86_64|i686|ppc|sh4|m68k|spc|m)$",
    re.IGNORECASE,
)


def canonicalize_url(url):
    """Remove formatting that differs per class in the dataset but says nothing
    about whether a URL is malicious.

    "https://www.Google.com/"  ->  "google.com"
    "http://x.com/a/b/#frag"   ->  "x.com/a/b"
    """
    u = str(url).strip()
    u = _SCHEME_RE.sub("", u)          # scheme: a per-class collection artifact
    u = u.split("#", 1)[0]             # fragment: never sent to the server
    u = _WWW_RE.sub("", u)             # "www." was stripped from all dataset URLs

    # Hostnames are case-insensitive; paths are not, so only the host is lowered.
    cut = len(u)
    for sep in ("/", "?"):
        i = u.find(sep)
        if i != -1:
            cut = min(cut, i)
    u = u[:cut].lower() + u[cut:]

    return u.rstrip("/")               # "google.com/" and "google.com" are the same URL


def split_url(canonical):
    """Split a canonical URL (no scheme) into host, port flag, path and query."""
    cut = len(canonical)
    for sep in ("/", "?"):
        i = canonical.find(sep)
        if i != -1:
            cut = min(cut, i)
    netloc, rest = canonical[:cut], canonical[cut:]

    if "?" in rest:
        path, query = rest.split("?", 1)
    else:
        path, query = rest, ""

    host = netloc.rsplit("@", 1)[-1]   # drop any "user:pass@" prefix
    has_port = 0
    m = _PORT_RE.search(host)
    if m:
        host = host[: m.start()]
        has_port = 1

    return host, has_port, path, query


# ── Feature groups ────────────────────────────────────────────────────────────
SUSPICIOUS_WORDS = [
    "login", "verify", "update", "secure", "account",
    "bank", "paypal", "signin", "free", "bonus",
]


def shannon_entropy(text):
    if not text:
        return 0.0
    n = len(text)
    return -sum((c / n) * math.log2(c / n) for c in Counter(text).values())


def length_features(url, host, path, query):
    return {
        "url_length": len(url),
        "hostname_length": len(host),
        "path_length": len(path),
        "query_length": len(query),
        "num_subdirectories": path.count("/"),
    }


def char_features(url, host):
    return {
        "num_digits": sum(c.isdigit() for c in url),
        "num_letters": sum(c.isalpha() for c in url),
        "num_special_chars": len(_NON_ALNUM_RE.findall(url)),
        "num_dots": url.count("."),
        "num_hyphens": url.count("-"),
        "num_underscores": url.count("_"),
        "num_at": url.count("@"),
        "num_question": url.count("?"),
        "num_equal": url.count("="),
        "num_percent": url.count("%"),
        "num_ampersand": url.count("&"),
        "host_num_digits": sum(c.isdigit() for c in host),
        "host_num_hyphens": host.count("-"),
    }


def token_features(url):
    tokens = [t for t in _TOKEN_SPLIT_RE.split(url) if t]
    if not tokens:
        return {"num_tokens": 0, "avg_token_length": 0.0, "longest_token_length": 0}
    lengths = [len(t) for t in tokens]
    return {
        "num_tokens": len(tokens),
        "avg_token_length": float(np.mean(lengths)),
        "longest_token_length": max(lengths),
    }


def suspicious_features(url):
    lowered = url.lower()
    return {f"has_{word}": int(word in lowered) for word in SUSPICIOUS_WORDS}


# TLDs heavily abused for phishing/malware (Spamhaus / Interisle reports).
SUSPICIOUS_TLDS = {
    "tk", "ml", "ga", "cf", "gq", "xyz", "top", "club", "online", "site", "icu",
    "buzz", "work", "info", "ru", "cn", "su", "pw", "cc", "live", "shop", "vip",
    "rest", "fit", "click", "link", "loan", "win", "bid", "men", "date", "review",
    "country", "stream", "download", "racing", "kim", "science", "party", "gdn",
    "mom", "zip", "cyou", "sbs", "cfd", "monster", "quest", "bar",
}
# Generic and institutional TLDs that are expensive or restricted to register.
TRUSTED_TLDS = {"com", "org", "net", "edu", "gov", "mil", "int"}
# Second-level labels under which the registrable name sits one level deeper
# ("bbc.co.uk" -> "bbc", "example.com.br" -> "example").
_SECOND_LEVEL = {"co", "com", "net", "org", "gov", "edu", "ac", "ne", "or", "go", "gob", "nic"}
# Brands most commonly impersonated in phishing URLs.
BRANDS = [
    "paypal", "apple", "appleid", "icloud", "google", "gmail", "microsoft", "outlook",
    "office365", "amazon", "netflix", "facebook", "instagram", "whatsapp", "linkedin",
    "twitter", "ebay", "dropbox", "docusign", "adobe", "chase", "wellsfargo",
    "bankofamerica", "citibank", "hsbc", "barclays", "santander", "steam", "yahoo",
    "dhl", "fedex", "usps", "binance", "coinbase", "metamask", "blockchain",
]
URL_SHORTENERS = {
    "bit.ly", "goo.gl", "tinyurl.com", "t.co", "ow.ly", "is.gd", "buff.ly", "adf.ly",
    "bit.do", "cutt.ly", "shorturl.at", "rebrand.ly", "tiny.cc", "rb.gy", "t.ly",
    "s.id", "v.gd", "qr.ae", "lnkd.in", "db.tt", "x.co", "u.to", "bl.ink",
}


def registered_name(labels):
    """Best-effort registrable label without a public-suffix list."""
    if len(labels) < 2:
        return labels[0] if labels else ""
    if len(labels) >= 3 and len(labels[-1]) == 2 and labels[-2] in _SECOND_LEVEL:
        return labels[-3]
    return labels[-2]


def domain_features(host, has_port, url):
    labels = [p for p in host.split(".") if p]
    is_ip = bool(_IPV4_RE.match(host) or _HEX_IP_RE.match(host))
    tld = "" if is_ip or len(labels) < 2 else labels[-1]
    reg = "" if is_ip else registered_name(labels)
    lowered = url.lower()
    letters = [c for c in host if c.isalpha()]
    return {
        "has_ip_address": int(is_ip),
        "has_port": has_port,
        "tld_length": len(tld),
        "num_subdomains": 0 if is_ip else max(len(labels) - 2, 0),
        "tld_is_suspicious": int(tld in SUSPICIOUS_TLDS),
        "tld_is_trusted": int(tld in TRUSTED_TLDS),
        "is_url_shortener": int(host in URL_SHORTENERS),
        # brand name used somewhere other than as the site's own domain name,
        # e.g. "paypal.com.secure-login.tk" or "evil.com/apple/verify"
        "brand_impersonation": int(any(b in lowered and b != reg for b in BRANDS)),
        "registered_name_length": len(reg),
        "host_vowel_ratio": (sum(c in "aeiou" for c in letters) / len(letters)) if letters else 0.0,
    }


def path_features(path):
    lowered = path.lower()
    return {
        "path_has_php": int(".php" in lowered),
        "path_has_html": int(".htm" in lowered),
        "path_has_executable": int(bool(_EXECUTABLE_EXT_RE.search(lowered))),
    }


def entropy_features(url, host):
    return {
        "url_entropy": shannon_entropy(url),
        "host_entropy": shannon_entropy(host),
    }


def extract_all_features(url):
    """Return the feature dict for one URL (raw, as typed or scanned)."""
    canonical = canonicalize_url(url)
    host, has_port, path, query = split_url(canonical)

    features = {}
    features.update(length_features(canonical, host, path, query))
    features.update(char_features(canonical, host))
    features.update(token_features(canonical))
    features.update(suspicious_features(canonical))
    features.update(domain_features(host, has_port, canonical))
    features.update(path_features(path))
    features.update(entropy_features(canonical, host))
    return features


FEATURE_NAMES = list(extract_all_features("example.com").keys())


def url_to_dataframe(url, feature_names=None):
    """One-row DataFrame in the column order a fitted model expects."""
    df = pd.DataFrame([extract_all_features(url)])
    return df[list(feature_names) if feature_names is not None else FEATURE_NAMES]


# ── Dataset build ─────────────────────────────────────────────────────────────
def build_processed_dataset(raw_path=RAW_DATASET, out_path=PROCESSED_DATASET):
    raw = pd.read_csv(raw_path, usecols=["url", "type"], low_memory=False)
    raw = raw.dropna(subset=["url", "type"])
    print(f"Raw rows: {len(raw):,}")

    raw["canonical"] = raw["url"].map(canonicalize_url)
    raw = raw[raw["canonical"] != ""]

    # Different raw strings can collapse to the same canonical URL
    # ("x.com/" vs "http://x.com"). Keep one copy, and drop canonical URLs that
    # carry conflicting labels -- otherwise identical inputs would sit in both
    # train and test, inflating the test score.
    n_labels = raw.groupby("canonical")["type"].transform("nunique")
    conflicting = int((n_labels > 1).sum())
    raw = raw[n_labels == 1].drop_duplicates(subset="canonical", keep="first")
    print(f"Dropped {conflicting:,} rows whose canonical URL had conflicting labels")
    print(f"Unique canonical URLs: {len(raw):,}")

    features = pd.DataFrame(
        [extract_all_features(u) for u in raw["url"]], columns=FEATURE_NAMES
    )
    features["type"] = raw["type"].to_numpy()
    features.to_csv(out_path, index=False)

    print(f"Saved {out_path} ({len(features):,} rows, {len(FEATURE_NAMES)} features)")
    print(features["type"].value_counts().to_string())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="SafeQR URL feature extractor")
    parser.add_argument("--build", action="store_true",
                        help="rebuild the processed training CSV from the raw dataset")
    parser.add_argument("--url", help="URL to featurize (prompts if omitted)")
    args = parser.parse_args()

    if args.build:
        build_processed_dataset()
    else:
        url = args.url if args.url else input("Enter url: ")
        print(f"canonical: {canonicalize_url(url)}")
        print(extract_all_features(url))
