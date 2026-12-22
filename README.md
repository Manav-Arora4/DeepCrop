# Modular Multimodal AI Crop Health & Yield Optimization Platform

> **Final Year AI/ML University Project**  
> A modular, full-stack agricultural AI decision-support platform combining Computer Vision, IoT sensor monitoring, Multimodal Machine Learning, and LLM-powered Retrieval-Augmented Generation (RAG).
>
> Project overseen by Dr. Swarna Kolaventi.

---

## 🏛️ System Architecture

```text
                        CROP / PLANT
                              |
              +---------------+---------------+
              |                               |
        Leaf Imagery                     IoT Sensors
   (RGB Smartphone / Camera)      (Moisture, pH, Temp, Humid)
              |                               |
              v                               v
      Computer Vision                   FastAPI REST
     (EfficientNetB0)                 (Ingestion/Validate)
              |                               |
       Disease & Confidence                   |
              |                               |
              +---------------+---------------+
                              |
                              v
                   Multimodal ML Engine
                (Disease-Risk Fusion Model)
                              |
                              v
                  RAG + Ollama LLM Engine
              (Knowledge Grounded Advisory)
                              |
                              v
                    React + Vite Dashboard
```

---

## 🚀 Quick Start

**Already set up?** Start and stop the whole stack (Docker + Postgres, Ollama, backend, frontend) with one command each:

```bash
py start.py          # starts everything and opens http://localhost:5173/dashboard
py stop.py           # stops backend, frontend and Postgres (add --all to also quit Ollama and Docker Desktop)
```

Server output goes to `logs/`. The steps below are the first-time setup.

### 1. Prerequisites
- **Python 3.11+** with [uv](https://github.com/astral-sh/uv) or standard `pip`
- **Node.js 20+** with [pnpm](https://pnpm.io) or `npm`
- **Docker** & **Docker Compose**
- **Ollama** installed locally (or running in Docker)

### 2. Environment Setup
```bash
cp .env.example .env
```

### 3. Start Database & Backend
```bash
# Start PostgreSQL via Docker Compose
docker compose up postgres -d

# Install backend dependencies into the repo venv (first time only).
# For GPU inference, install CUDA PyTorch first: see ml/cv/requirements.txt
py -3.12 -m venv .venv
.venv/Scripts/python -m pip install -e "./backend[dev]"

# Start the backend FROM THE REPO ROOT (it imports itself as the `backend` package)
.venv/Scripts/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload

# Run the backend tests
.venv/Scripts/python -m pytest backend/tests -q
```

### 4. Start Frontend
```bash
cd frontend
npm install
npm run dev
```
Open http://localhost:5173. The dev server forwards `/api` calls to the backend on port 8000.

### 5. Local LLM Setup
Ensure Ollama is running and download the model:
```bash
ollama pull mistral
```

---

## 📱 Android app

Download the APK from the [latest release](https://github.com/Manav-Arora4/DeepCrop/releases/latest) and install it on your phone
(allow "install unknown apps"). The published build is a **LAN test build**: it connects to a backend on a fixed
local address, so it only works when the phone and the backend PC share a Wi-Fi network and that address still matches.
To use your own backend, or a hosted one, rebuild it as described in [docs/android.md](docs/android.md).

## 📦 Project Structure

```
FinalYearProject/
├── backend/                  # FastAPI backend application
│   ├── api/                  # REST API routes & dependencies
│   ├── core/                 # Config, Database engine, Logging
│   ├── models/               # SQLAlchemy 2.0 Async ORM models
│   ├── schemas/              # Pydantic v2 schemas
│   ├── services/             # Core service logic (CV, RAG, LLM, Risk, Sensor)
│   ├── migrations/           # Alembic database migrations
│   └── tests/                # Unit and Integration test suite
├── crops/                    # Modular crop definitions
│   ├── base.py               # AbstractCropModule base class
│   ├── __init__.py           # CropRegistry discovery system
│   ├── tomato/               # Fully implemented Tomato module
│   └── onion/                # Stub Onion module (demonstrating modularity)
├── ml/                       # Machine Learning codebase
│   ├── cv/                   # Computer Vision (EfficientNetB0, data loaders, training)
│   ├── disease_risk/         # Multimodal Disease Risk (RF, XGBoost, feature builder)
│   └── yield/                # Future Yield Optimization stub
├── frontend/                 # React 18 + Vite + TypeScript + TailwindCSS
├── esp32/                    # ESP32 Arduino firmware for IoT hardware
├── cad/                      # 3D design of the field unit (STEP, printable STLs, browser viewer)
├── scripts/                  # Seed scripts, data ingestion, benchmarks
└── docs/                     # Academic documentation & architecture guides
```

---

## 🧊 3D Design (CAD)

The `cad/` folder has a 3D model of the finished field unit: the ESP32-S3 case on a stake, the DHT22 shield and the soil probes in a tomato pot. You can view it in a browser without installing CAD software:

- **Printable parts:** click any `.stl` in [`cad/out/print/`](cad/out/print/) on GitHub to rotate it in 3D.
- **Full assembly:** drag `cad/out/field_unit_assembly.step` onto [3dviewer.net](https://3dviewer.net). It's free and needs no account.
- **Interactive viewer with labelled parts:** run this, and it opens in the Helium browser:

```bash
py cad/open_viewer.py
```

[`cad/README.md`](cad/README.md) has the full instructions, including Onshape and how to change the design.

---

## 🔬 Academic & Scientific Rigor

1. **Leakage-Aware Splits**: PlantVillage contains multiple photos of the same physical leaf. `scripts/data/setup_datasets.py` assigns each image its official `leaf_id` from the dataset's `leaf-map.json`, which covers 12,815 of 18,160 tomato images, so splits can be made by leaf instead of by image. See [DATASETS.md](DATASETS.md) for how the remaining unmapped images are handled.
2. **Transparent Model States**: Predictions clearly reflect their status (`ready`, `demo`, `unavailable`, `error`) in all API responses and UI badges.
3. **Data Provenance**: Every sensor reading records its `data_source` (`real`, `simulated`, `manual`) across the entire stack.
4. **Grounded RAG**: Advisory prompts are strictly grounded in agronomic knowledge bases without hallucinating unobserved parameters.
