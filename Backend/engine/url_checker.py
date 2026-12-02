"""URL verdict service used by the Flask backend (Backend/app.py).

Runs the same pipeline as demo_gpt_url.py -- two random forests, each with a
decision path, arbitrated by the LLM -- but returns a dict instead of printing,
and still answers when the LLM server is down (the forests decide alone).
"""
import threading

import demo_gpt_url as demo
from processing.feature_extractor import canonicalize_url, url_to_dataframe

CATEGORIES = demo.CATEGORIES

# A request should never hang on the LLM: fail after this many seconds and fall
# back to the forests. call_llm() already retries, so the client itself doesn't.
LLM_TIMEOUT_SECONDS = 90


class UrlChecker:
    def __init__(self):
        print("Loading URL models (this takes a few seconds)...")
        client, model1, model2, feature_names, q1, q3 = demo.load_resources()
        self.client = client.with_options(timeout=LLM_TIMEOUT_SECONDS, max_retries=0)
        self.model1, self.model2 = model1, model2
        self.feature_names = feature_names
        self.q1, self.q3 = q1, q3
        print("URL models loaded.")

    def check(self, url):
        row = url_to_dataframe(url, self.feature_names).iloc[0]

        forests = []
        for model in (self.model1, self.model2):
            pred, conf = demo.predict_with_confidence(model, row, self.feature_names)
            path = demo.extract_path(model, row, self.feature_names, self.q1, self.q3)
            forests.append({"prediction": str(pred), "confidence": conf, "path": path})

        llm_text, llm_verdict, llm_error = None, None, None
        try:
            llm_text = demo.call_llm(
                self.client,
                forests[0]["prediction"], forests[0]["confidence"], forests[0]["path"],
                forests[1]["prediction"], forests[1]["confidence"], forests[1]["path"],
            )
            parsed = demo.parse_llm_category(llm_text)
            llm_verdict = parsed if parsed in CATEGORIES else None
        except Exception as e:  # LLM server down, timeout, bad response...
            llm_error = f"{type(e).__name__}: {e}"
            print(f"  [LLM unavailable: {llm_error}]")

        if llm_verdict:
            verdict, source = llm_verdict, "llm"
        else:
            # No usable LLM answer: take the forests' shared answer, or the more
            # confident forest if they disagree.
            best = max(forests, key=lambda f: f["confidence"])
            verdict, source = best["prediction"], "random_forest"

        return {
            "url": url,
            "canonical_url": canonicalize_url(url),
            "verdict": verdict,
            "verdict_source": source,
            "llm_response": llm_text,
            "llm_error": llm_error,
            "random_forests": forests,
        }


_checker = None
_lock = threading.Lock()


def get_checker():
    """Load the (large) models once per process, on first use."""
    global _checker
    if _checker is None:
        with _lock:
            if _checker is None:
                _checker = UrlChecker()
    return _checker
