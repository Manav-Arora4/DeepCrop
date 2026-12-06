# DeepCrop Android app

The app is the existing React dashboard wrapped with [Capacitor](https://capacitorjs.com). All ML (leaf model,
sensor-risk model, RAG + Groq advisor) stays on the backend; the phone only shows data and uploads leaf photos.

```
ESP32 ──HTTPS + device key──▶  hosted FastAPI + Postgres  ◀──HTTPS + app key──  Android app
```

## 1. Host the backend

Needs about 2 GB RAM, so free 512 MB tiers (Render, Railway) will not run it.

1. **Database:** create a free Postgres on Neon; use its URL as `DATABASE_URL` in the form
   `postgresql+asyncpg://USER:PASS@HOST/DB` (replace `sslmode=require` with `ssl=require` for asyncpg).
2. **API:** `Dockerfile.cloud` at the repo root builds the server. Fly.io fits well because `fly deploy`
   uploads the working folder, including the git-ignored model weights (`*.pth`, `*.joblib`). A git-based
   host (Hugging Face Spaces) would ship without them and silently fall back to the demo CV model.
3. **Secrets** (host secret store, never committed): `DATABASE_URL`, `GROQ_API_KEY`, `LLM_PROVIDER=groq`,
   `LLM_FALLBACK_TO_OLLAMA=false`, `APP_API_KEY`, `DEVICE_API_KEY` (two different long random strings),
   `ALLOWED_ORIGINS=https://localhost,capacitor://localhost`, `SIMULATION_MODE=false` if you don't want fake data.
4. Check: `GET https://<host>/health` returns `healthy`.

Auth is a simple `X-API-Key` header. Leaving both keys empty turns auth off, which is what local development uses.
The device key only works on `POST /sensors/reading` and `/devices/*`; the app key works everywhere.

## 2. Point the ESP32 at it

In `esp32/firmware/tomato_node/config.h` set `API_BASE_URL "https://<host>"` and `DEVICE_API_KEY "<key>"`, then
re-flash. HTTPS uses `setInsecure()`: traffic is encrypted but the server certificate is not verified. Acceptable
for a demo; pin the certificate for anything real.

## 3. Build the APK

One-time on the PC: install **Android Studio** (it bundles the Android SDK and a JDK 21).

```powershell
cd frontend
copy .env.production.example .env.production   # then set VITE_API_URL=https://<host>
npm run build:android                           # builds the web app and syncs it into frontend/android
npx cap open android                            # opens Android Studio: Build > Build APK(s)
```

The APK is at `frontend/android/app/build/outputs/apk/debug/app-debug.apk`. Copy it to the phone and install
it (allow "install unknown apps"). On first launch the app asks for the `APP_API_KEY`.

## Notes
- The phone needs internet; it no longer has to share Wi-Fi with the PC.
- The Leaf scan page shows **Take photo / From gallery** buttons in the app (native camera plugin).
- Free hosts sleep when idle, so the first request after a while can take 30 s or more.
