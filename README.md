# Vision.AI

Screening and education app for lesion self-exams on melanated skin (Fitzpatrick IV–VI). **Not a diagnostic instrument.** If `backend/data/vision_cnn.onnx` exists, analysis uses an EfficientNet-B0 trained on HAM10000 dermoscopy (Africa EHR, all phototypes, with darker photos oversampled) plus Fitzpatrick17k clinical photos of Fitzpatrick types 4–6 whose atlas label is a lesion in the seven-class set. Africa EHR phototype tags are provisional. Fitzpatrick17k labels are atlas labels. Otherwise it matches mean CIE Lab color against the Africa EHR index. Neither path diagnoses cancer.

## Layout

- `backend/` — FastAPI (`GET /health`, `POST /v1/analyze`)
- `frontend/` — Next.js 15 (onboarding, home, hidden-site guide, education, camera capture, results, local history)
- `backend/data/africa_ehr_index.json` — compact tabular index (no images)

Images are analyzed in memory and not stored on the server. Scan history lives in the browser (`localStorage`).

Build or refresh the Africa EHR index (downloads metadata only via the Hub rows API):

```bash
cd backend
source .venv/bin/activate
python scripts/build_africa_index.py
# optional Hub rows API (rate-limited):
python scripts/build_africa_index.py --source hub
# optional full datasets.load_dataset path (downloads image shards):
python scripts/build_africa_index.py --source datasets
```

## Run locally

Backend (Python 3.12+):

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Frontend:

```bash
cd frontend
npm install
npm run dev
```

Open [http://localhost:3000](http://localhost:3000). Next.js proxies `/api/v1/*` and `/api/health` to `http://127.0.0.1:8000` at runtime (`API_URL` to override).

## Use on an iPad without the Mac

The hosted site is the Render website, `https://vision-v1-web.onrender.com` (Render adds a suffix if that name is taken; the dashboard shows the real address). Open it in Safari, tap Share, then Add to Home Screen. Scan history stays on the device.

The free services sleep after about 15 minutes with no visits. The first open after that waits about a minute while the site and scanner wake up. The Mac does not need to be on.

Server push subscriptions do not survive a free-instance restart, because that plan has no disk.

Phone over HTTPS while developing on this Mac (API on :8000, web on :3000):

```bash
./scripts/tunnel.sh
```

Use the printed `https://….trycloudflare.com` link. It changes each time the tunnel restarts. A named Cloudflare tunnel (fixed URL) needs a domain on Cloudflare; this project uses a quick tunnel so no domain is required.

## Open as an iOS app in Xcode

Vision.AI includes a Capacitor iOS project that loads the same HTTPS app inside a native
container. Keep the Mac awake and start the backend, frontend, and Cloudflare tunnel first.
Then copy the current tunnel URL into the iOS project and open Xcode:

```bash
./scripts/configure-ios.sh https://your-current-link.trycloudflare.com
```

Capacitor 8 uses Swift Package Manager, so Xcode opens
`frontend/ios/App/App.xcodeproj` (there is no CocoaPods `.xcworkspace`). Select an iPhone
Simulator and press Run. For a physical iPhone, select the `App` target, open **Signing &
Capabilities**, choose your Apple development team, connect the phone, and press Run.

Run `configure-ios.sh` again whenever Cloudflare prints a new URL. Run it after native/web
configuration changes too so Capacitor copies the latest settings. If the project is opened
without a configured URL, it shows setup instructions instead of a blank screen.

The iOS shell has camera and photo-library usage descriptions and uses the Vision.AI icon.
Browser Web Push is hidden in the native shell because native iOS notifications require APNs;
the PWA's update alerts continue to work in Safari/Home Screen mode. This development build
still depends on the Mac-hosted FastAPI/Next.js stack and is not suitable for App Store
distribution until the app has a stable hosted HTTPS URL.

Same images as production:

```bash
docker compose up --build
```

## Deploy (Render, free)

`render.yaml` defines two free web services. The website proxies to the scanner. After the private GitHub repo exists, sign in at [render.com](https://render.com) with GitHub (no credit card) and create a Blueprint from this repo.

The iPad address is the website service URL. The Cloudflare tunnel above remains the way to reach a copy running on this Mac.

## Deploy (Fly.io)

Apps `vision-v1-web` and `vision-v1-api` still exist but machines are **parked at 0** (`min_machines_running = 0`) so the trial is not billed. Leave them parked. Phone and iPad access is the Render website above.

When you want Fly again, public HTTPS is `vision-v1-web`; the scanner is `vision-v1-api`. The website calls the API over HTTPS (`API_URL=https://vision-v1-api.fly.dev`).

```bash
fly auth login
fly apps create vision-v1-api --org personal
fly apps create vision-v1-web --org personal
fly secrets set MELANATED_PUSH_TOKEN=... -a vision-v1-api
cd backend && fly deploy
cd ../frontend && fly deploy
```

Notify phones after an update (API must have `MELANATED_PUSH_TOKEN`):

```bash
cd backend
PYTHONPATH=. .venv/bin/python scripts/notify_update.py \
  --api https://vision-v1-api.fly.dev/v1/push/broadcast \
  --token "$MELANATED_PUSH_TOKEN" \
  --title "Vision.AI update" \
  --body "New scanner is live."
```

## API

`POST /v1/analyze` — `multipart/form-data` with `image` (JPEG/PNG/WebP, ≤8 MB), optional `site` (`palm|sole|nail|mucosa|other`) and `notes`. Returns a risk tier, screening report, and `analysis_mode` (`ham10000_cnn_mixed`, `africa_ehr_knn`, or `stub`).

Mixed CNN (Africa EHR dermoscopy plus Fitzpatrick17k-C darker-skin lesion photos). Image caches stay local; the repo only stores the ONNX file and its metadata. The previous I–II weights are kept as `vision_cnn_ii.onnx.bak`.

```bash
cd backend
source .venv/bin/activate
pip install -r requirements-cnn-train.txt
PYTHONPATH=. python scripts/train_darker_skin_cnn.py
```

Training uses a **lesion-level** split and prints per-class recall plus melanoma / cancer AUROC (not only overall accuracy). Photo quality flags (blur, darkness, tiny lesion, odd framing) override the class name with “unreliable — get this checked.”
