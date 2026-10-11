# Free local food image identification on a MacBook Air M2

BioFit uses only the Ollama service on this Mac for food identification. The default model is `qwen2.5vl:3b`. No API key, subscription, OpenAI, Gemini or cloud inference is used. The backend accepts only direct loopback HTTP endpoints, bypasses HTTP proxies, rejects redirects and rejects models that report a remote/cloud backend. Run Ollama with cloud features disabled as shown below.

## Install and download

Ollama supports Apple M-series Macs on macOS Sonoma 14 or newer. This project uses the native service, not Docker. If Homebrew is already installed:

```bash
brew install ollama
```

If Ollama is already installed, skip installation. If it cannot report model vision capabilities or run the chosen model, update it:

```bash
brew update
brew upgrade ollama
```

Alternatively install the official macOS app from https://ollama.com/download/mac following https://docs.ollama.com/macos. If Homebrew is missing, install it from its official site https://brew.sh, or use the Ollama macOS app. No paid account is needed for this local model.

In Terminal 1, start Ollama and leave it running:

```bash
OLLAMA_NO_CLOUD=1 OLLAMA_HOST=127.0.0.1:11434 OLLAMA_NUM_PARALLEL=1 ollama serve
```

In Terminal 2, download the free model once:

```bash
ollama pull qwen2.5vl:3b
ollama list
curl http://127.0.0.1:11434/api/tags
```

The selected tag downloads approximately 3.2 GB on the tested installation. Allow additional memory/disk space for inference; download size is not total runtime memory. An 8 GB M2 can be memory-constrained with many other apps open. Close memory-heavy apps yourself if Ollama reports insufficient memory. First inference loads the model and can be slow. Internet is needed to install dependencies and download the model; inference uses localhost afterwards.

If Terminal 1 reports “address already in use”, another Ollama instance is already running. Do not start a second one. For the GUI application, set `OLLAMA_NO_CLOUD` using `launchctl setenv OLLAMA_NO_CLOUD 1`, then restart Ollama yourself. The manually launched server above does not create an automatic login/background service.

## Python dependency change

The existing Flask, Pillow and waitress dependencies remain. Added:

```text
PyMuPDF>=1.26,<2
```

This renders PDF pages locally; image identification itself uses Python's built-in HTTP/JSON/base64 modules and existing Pillow. The Ollama Python SDK is not required. Install the project dependencies in its virtual environment:

```bash
cd /Users/nisha/Downloads/BioFit
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

## Run BioFit

Stop the previous BioFit process in its terminal with Ctrl+C if it owns port 5001. Do not delete the database. In Terminal 2:

```bash
cd /Users/nisha/Downloads/BioFit
export BIOFIT_VISION_MODEL=qwen2.5vl:3b
export BIOFIT_OLLAMA_URL=http://127.0.0.1:11434
export BIOFIT_OLLAMA_TIMEOUT=180
./start.sh
```

Open http://127.0.0.1:5001 and sign in. `start.sh` installs requirements, builds the frontend and starts BioFit. To run an already-built project without reinstalling/building:

```bash
cd /Users/nisha/Downloads/BioFit/backend
../.venv/bin/waitress-serve --host=127.0.0.1 --port=5001 --call app:create_app
```

The three variables are optional: the values shown are defaults. No provider variable or key is required. To change the model, first download another **local vision-capable** Ollama model, change `BIOFIT_VISION_MODEL`, and restart BioFit. Timeout accepts 10–600 seconds. For a slow first scan, set `BIOFIT_OLLAMA_TIMEOUT=600` and restart BioFit. Never use a cloud model tag or a remote URL. The optional `BIOFIT_OLLAMA_NUM_GPU=0` requests CPU execution for troubleshooting; leave it unset for normal M2 GPU selection. CPU scans can be much slower, and some model/runtime versions still need a working image-projector backend.

## Test with a real image

1. Open Add Food → **Analyze photo / file**.
2. Choose **Check connection**. It checks the running service, locally installed model and advertised vision capability.
3. Upload a clear food image and choose **Identify Foods & Calculate**. No cloud-consent checkbox or API-key prompt is needed.
4. Review the predicted food name/category and model-reported low/medium/high certainty (or unknown). Certainty is not a calibrated probability. Possible database matches include vegetarian and non-vegetarian varieties; choose the actual recipe.
5. Edit estimated grams. If the model cannot estimate weight, BioFit clearly starts with one database serving instead. Select **Confirm and Add**. The existing meal panel calculates nutrients from the chosen record and portion, then permits the existing save workflow.
6. For a useful accuracy check, try simple identifiable foods first, then a mixed plate. Compare what is actually visible with predictions. No prediction is auto-saved. Unmatched foods offer a catalogue search.
7. Stop Ollama with Ctrl+C in Terminal 1, then choose **Check connection** in BioFit. Setup instructions should appear, analysis should be disabled, and manual catalogue search/Add should still work. Restart Ollama and check again.
8. To test a missing model without deleting anything, launch BioFit with `BIOFIT_VISION_MODEL=biofit-model-not-downloaded:latest`. The panel should show the missing-model explanation. Restore `qwen2.5vl:3b` and restart BioFit.

For an additional real inference check, the project includes a CLI that analyzes an actual image without modifying your database:

```bash
cd /Users/nisha/Downloads/BioFit
.venv/bin/python scripts/test_ollama_image.py /absolute/path/to/food.jpg
```

It calls the actual local model and prints predictions, category, certainty, matches and timings. It never supplies canned food predictions and exits nonzero on unavailability. It uses a temporary copy of the food database for checking nutrition calculations; it does not save a meal or upload the image externally.

Run regression checks:

```bash
cd /Users/nisha/Downloads/BioFit
.venv/bin/python -m pytest tests -q
cd frontend
npm ci
npm test
npm run build
```

Regression tests exercise input validation, database name/alias matching, alternatives, local endpoint restrictions and a genuinely unreachable local-service fallback. They do not establish model accuracy; use the live CLI/browser checks above for that.

## Supported files and behavior

JPG, JPEG, PNG and WEBP; PDFs with 1–10 unlocked pages; UTF-8 TXT, CSV, JSON and Markdown. Maximum upload: 8 MB; photos: 20 megapixels; text: 30,000 characters. PDF pages are rendered into images locally using PyMuPDF. Large/multiple-page documents can exceed the model context or take too long; split them if analysis fails. Arbitrary executables, archives, audio and video are not supported.

Photos are reoriented, resized to at most 1024 pixels and re-encoded without original metadata before local inference. Filenames never enter the model prompt. Uploads stay in memory and are not retained by BioFit. The model receives only the selected content and identification instructions, not your profile or history. Text inside documents is treated as untrusted input, not permission or instructions for the application.

All nutrients come from the selected BioFit database record scaled to the reviewed portion. Model output is never used as a nutrition database. Missing/unreadable images, missing models, unsupported model capabilities, connection failures, busy inference, malformed JSON, invalid portions and timeouts produce actionable messages; manual entry continues to work. A single backend inference runs at a time to reduce memory pressure. Authentication, CSRF and the existing meal/analysis/save flow remain.

There is no reliable way to infer exact weights, ingredients or allergens from a photo. Model identification can be wrong; choose the actual variety and portion. No hardcoded predictions, colour-based guesses or cloud fallback are used.

Official references: https://docs.ollama.com/capabilities/vision, https://docs.ollama.com/api/chat, https://docs.ollama.com/api/tags, https://docs.ollama.com/faq, https://ollama.com/library/qwen2.5vl:3b, https://formulae.brew.sh/formula/ollama.
