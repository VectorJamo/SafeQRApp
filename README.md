# Safe QR Code Scanner App

The frontend is an Expo (React Native) app. The backend is a Flask server that listens on port `5000`.

Run the two apps in separate terminals. Start the backend first, then the frontend, so the phone can reach the server when a QR code is scanned.

What is needed:

- Node.js (current LTS) and npm
- Python 3 and pip
- The [Expo Go](https://expo.dev/go) app on a phone, or an Android emulator / iOS simulator
- The phone and the computer on the same Wi-Fi network (required when you use a physical phone)

## Starting the frontend app

From the project root:

```bash
cd Frontend
npm install
npm start
```

`npm start` runs the Expo dev server. In the terminal that opens:

- Press `a` to open an Android emulator
- Press `i` to open the iOS simulator (macOS only)
- Scan the QR code with Expo Go on your phone

On Windows, `npm run android` starts the Android target directly. `npm run web` starts the web target, but scanning needs a device camera, so use Expo Go or an emulator for the full flow.

The first time you open the scanner, the app asks for camera permission. Allow it, then point the camera at a QR code. The result screen shows the extracted URL, checks it with the backend automatically, and shows a one-word verdict. Tap "Show more info" to read the LLM's explanation.

The app posts that URL to the backend from `Frontend/app/Result.tsx` (the `CHECK_URL_ENDPOINT` constant):

```text
http://10.0.0.136:5000/checkurl
```

Replace `10.0.0.136` with your computer's LAN address before you scan from a phone. On Windows, run `ipconfig` and use the IPv4 address of your Wi-Fi adapter. The phone cannot use `localhost` or `127.0.0.1`, because those point at the phone itself. After you change the address, reload the app in Expo Go.

## Starting the backend app

From the project root, install the dependencies once, then start the server:

```bash
cd Backend
pip install flask scikit-learn pandas numpy openai python-dotenv requests
python app.py
```

On Windows, if `python` or `pip` is not on your PATH, use:

```bash
py -m pip install flask scikit-learn pandas numpy openai python-dotenv requests
py app.py
```

The trained models (`engine/models/rf_url_seed1.pkl`, `rf_url_seed2.pkl`) must exist before you start the server. They are not in git; build them as described in the engine's training steps. The server loads them at startup, which takes a few seconds, and then prints `Running on ...`.

The written explanation comes from a local LLM served by [Ollama](https://ollama.com) (`ollama pull llama3.1:8b`, then keep Ollama running). If Ollama is not running, scans still work: the verdict then comes from the two random forests alone, and the app says the explanation is unavailable.

The server binds to `0.0.0.0` on port `5000`, so other devices on your network can reach it. Leave this terminal open while you use the app. Each scan prints `URL Received:` followed by the URL, then the verdict.

If the phone cannot connect:

- Confirm the backend terminal is still running
- Confirm the address in `Frontend/app/Result.tsx` matches this computer's LAN IPv4 address
- Allow inbound connections on port `5000` in Windows Firewall when Windows prompts you, or add an inbound rule for that port
- Keep the phone and the computer on the same network

The check endpoint is `POST /checkurl` with a JSON body of `{ "url": "<scanned url>" }`. A successful call returns HTTP 200 with JSON like:

```json
{
  "verdict": "benign",
  "verdict_source": "llm",
  "llm_response": "Most likely URL category: benign ...",
  "llm_error": null,
  "random_forests": [{ "prediction": "benign", "confidence": 0.69, "path": "..." }, { "...": "..." }],
  "url": "https://www.google.com/",
  "canonical_url": "google.com"
}
```

`verdict` is one of `benign`, `phishing`, `malware` or `defacement`. `verdict_source` is `llm`, or `random_forest` when the LLM was unavailable. A missing or invalid `url` returns HTTP 400.