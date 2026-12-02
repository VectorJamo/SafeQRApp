import sys
from pathlib import Path

from flask import Flask, jsonify, request

# The URL classifier lives in Backend/engine; make its modules importable.
sys.path.insert(0, str(Path(__file__).resolve().parent / "engine"))
from url_checker import get_checker  # noqa: E402

MAX_URL_LENGTH = 2048

# Initialize Flask application
app = Flask(__name__)


@app.route("/checkurl", methods=["POST"])
def receive_url():
    data = request.get_json(silent=True) or {}
    url = data.get("url")

    if not isinstance(url, str) or not url.strip():
        return jsonify({"error": "Request body must be JSON like {\"url\": \"https://...\"}"}), 400
    url = url.strip()
    if len(url) > MAX_URL_LENGTH:
        return jsonify({"error": f"URL is longer than {MAX_URL_LENGTH} characters"}), 400

    print("URL Received: ", url)

    try:
        result = get_checker().check(url)
    except Exception as e:
        app.logger.exception("URL check failed")
        return jsonify({"error": f"URL check failed: {type(e).__name__}"}), 500

    print(f"Verdict: {result['verdict']} (from {result['verdict_source']})")
    return jsonify(result), 200


# Start server
if __name__ == "__main__":
    # Load the ~1.3 GB of models now, so the first scan doesn't wait for it.
    get_checker()
    # use_reloader=False: the debug reloader runs this file in two processes,
    # which would load the models twice (and reload them on every code edit).
    app.run(host="0.0.0.0", port=5000, debug=True, use_reloader=False)
