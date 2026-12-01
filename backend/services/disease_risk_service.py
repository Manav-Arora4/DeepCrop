"""
Disease-risk service: weighted fusion of three separately built scorers (ml/fusion.py).

  photo   P(diseased) = 1 - P(healthy) from the leaf-photo model's stored class probabilities
  sensor  7-day risk from the sensor scorer (ml/sensor_risk), fed daily averages of the plant's
          last three days of readings (the model was trained on one observation per day)
  rag     grounded 0-1 assessment from the RAG + LLM scorer (ml/rag_risk); Ollama, or Groq with Ollama fallback

A scorer with no input, a demo/untrained model, or a failed grounding check is left out and
the remaining weights are renormalised. Weights are provisional until fitted on paired data,
so every result is stored with model_status "provisional" and its per-scorer breakdown.
"""

import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import get_settings
from backend.models.disease_risk_prediction import DiseaseRiskPrediction
from backend.models.image_prediction import ImagePrediction
from backend.models.plant import Plant
from backend.models.sensor_reading import SensorReading
from backend.schemas.prediction import DiseaseRiskRequest, DiseaseRiskResponse
from backend.services.crop_manager import CropManager
from ml.fusion import DEFAULT_WEIGHTS, fuse, photo_score

SENSOR_MODEL = Path("crops/{crop}/models/sensor_risk/sensor_risk_7d_v1.joblib")
FUSION_VERSION = "fusion_v1"
DAY = timedelta(days=1)
SENSOR_DAYS = 3  # the model's rolling features span its last 3 observations = 3 days
_sensor_models: Dict[str, Any] = {}


def _load_sensor_model(crop_id: str):
    if crop_id not in _sensor_models:
        path = Path(str(SENSOR_MODEL).format(crop=crop_id))
        if path.exists():
            import joblib
            _sensor_models[crop_id] = joblib.load(path)
        else:
            _sensor_models[crop_id] = None
    return _sensor_models[crop_id]


def to_response(r: DiseaseRiskPrediction) -> DiseaseRiskResponse:
    return DiseaseRiskResponse(
        id=r.id, crop_id=r.crop_id, plant_id=r.plant_id, risk_score=r.risk_score, risk_level=r.risk_level,
        contributing_factors=r.contributing_factors, model_version=r.model_version, model_status=r.model_status,
        components=r.components, timestamp=r.timestamp,
    )


class DiseaseRiskService:
    def __init__(self, db: AsyncSession, crop_manager: CropManager):
        self.db = db
        self.crop_manager = crop_manager
        self.settings = get_settings()

    async def _daily_means(self, plant_id: str, anchor_id: Optional[int]) -> List[Dict[str, Any]]:
        """Average the plant's readings into 24 h windows ending at the anchor reading, oldest first.

        The node posts every 5 s, but the sensor model was trained on one observation per day, so
        its "last 3 observations" features must mean the last 3 days, not the last 15 seconds.
        Window 0 is (anchor - 24 h, anchor], window 1 the 24 h before that, and so on. Windows with no
        readings are skipped. Only readings from the anchor's source are used, so live and simulated
        data never mix.
        """
        anchor = await self.db.get(SensorReading, anchor_id) if anchor_id else None
        if anchor is None:
            return []
        end = anchor.timestamp
        q = select(SensorReading.timestamp, SensorReading.temperature, SensorReading.humidity, SensorReading.moisture).where(
            SensorReading.plant_id == plant_id,
            SensorReading.data_source == anchor.data_source,
            SensorReading.timestamp > end - SENSOR_DAYS * DAY,
            SensorReading.timestamp <= end,
        )
        windows: Dict[int, list] = {}
        for ts, temp, hum, moist in (await self.db.execute(q)).all():
            windows.setdefault(min(int((end - ts) / DAY), SENSOR_DAYS - 1), []).append((temp, hum, moist))

        def mean(rows, i):
            vals = [r[i] for r in rows if r[i] is not None]
            return sum(vals) / len(vals) if vals else None

        return [{
            "timestamp": end - w * DAY, "temperature": mean(rows, 0), "humidity": mean(rows, 1),
            "moisture": mean(rows, 2), "n_readings": len(rows),
        } for w, rows in sorted(windows.items(), reverse=True)]

    def _sensor_features(self, days: List[Dict[str, Any]], growth_stage: str) -> Optional[pd.DataFrame]:
        from ml.sensor_risk.features import FEATURES, build_features
        rows = [{
            "plant_id": "p", "ts": d["timestamp"], "temperature_c": d["temperature"], "humidity_pct": d["humidity"],
            "soil_moisture_pct": d["moisture"],
            # The app stores calibrated-style pH, the model was trained on raw mV: hold the pH feature neutral
            "soil_ph_mv": 0.0, "watered_last_24h": "no", "growth_stage": growth_stage,
        } for d in days]
        df = pd.DataFrame(rows)
        if df[["temperature_c", "humidity_pct", "soil_moisture_pct"]].iloc[-1].isna().any():
            return None
        return build_features(df).iloc[[-1]][FEATURES]

    async def predict_risk(self, req: DiseaseRiskRequest) -> DiseaseRiskResponse:
        plant = await self.db.get(Plant, req.plant_id)
        growth_stage = (plant.growth_stage if plant and plant.growth_stage else "flowering")
        details: Dict[str, Any] = {}
        photo = sensor = rag = None

        # 1. Photo scorer
        cv_obj = await self.db.get(ImagePrediction, req.cv_prediction_id) if req.cv_prediction_id else None
        if cv_obj and cv_obj.model_status == "ready" and cv_obj.class_probabilities:
            photo = photo_score(cv_obj.class_probabilities)
            details["photo"] = {"disease": cv_obj.disease, "confidence": round(cv_obj.confidence, 3), "model": cv_obj.model_version}
        elif cv_obj:
            details["photo"] = {"skipped": f"photo model status is '{cv_obj.model_status}'"}

        # 2. Sensor scorer
        latest = await self.db.get(SensorReading, req.sensor_reading_id) if req.sensor_reading_id else None
        days = await self._daily_means(req.plant_id, req.sensor_reading_id) if latest else []
        model = _load_sensor_model(req.crop_id)
        if latest and model is not None:
            feats = self._sensor_features(days, growth_stage) if days else None
            if feats is not None:
                sensor = round(float(model.predict_proba(feats)[0, 1]), 4)
                details["sensor"] = {
                    "input": "daily means over 24 h windows", "days_used": len(days),
                    "readings_used": sum(d["n_readings"] for d in days),
                    "data_source": latest.data_source, "model": "sensor_risk_v1.0",
                }
        elif latest:
            details["sensor"] = {"skipped": "sensor model not trained (run python -m ml.sensor_risk.train)"}

        # 3. RAG + LLM scorer
        if latest and self.settings.LLM_PROVIDER in ("ollama", "groq"):
            from ml.rag_risk.scorer import score as rag_score
            hum = [d["humidity"] for d in days if d["humidity"] is not None]
            rag_readings = {
                "temperature_c": latest.temperature, "humidity_pct": latest.humidity, "soil_moisture_pct": latest.moisture,
                "humidity_mean_3": sum(hum) / len(hum) if hum else None, "humidity_max_3": max(hum) if hum else None,
            }
            photo_in = {"disease": cv_obj.disease, "confidence": cv_obj.confidence} if photo is not None else None
            try:
                s = self.settings
                llm = (dict(provider="groq", model=s.GROQ_MODEL, api_key=s.GROQ_API_KEY,
                            fallback_model=s.OLLAMA_MODEL if s.LLM_FALLBACK_TO_OLLAMA else None)
                       if s.LLM_PROVIDER == "groq" else dict(provider="ollama", model=s.OLLAMA_MODEL))
                r = await asyncio.wait_for(rag_score(
                    rag_readings, growth_stage, photo=photo_in, crop_id=req.crop_id,
                    base_url=s.OLLAMA_BASE_URL, **llm), timeout=150)
                if r.grounded:
                    rag = r.score
                    details["rag"] = {"likely_diseases": r.likely_diseases, "references": r.references,
                                      "evidence": r.evidence, "model": r.model, "provider": r.provider}
                else:
                    details["rag"] = {"skipped": "answer failed grounding checks", "failures": r.failures}
            except Exception as e:
                details["rag"] = {"skipped": f"LLM unavailable ({type(e).__name__})"}

        if photo is None and sensor is None and rag is None:
            score, level, status = 0.0, "unknown", "provisional"
            factors = ["Not enough input: add a sensor reading or scan a leaf"]
            components = {"missing": ["photo", "sensor", "rag"], "details": details}
        else:
            fused = fuse(photo=photo, sensor=sensor, rag=rag)
            score, level, status = fused.score, fused.level, "provisional"
            names = {"photo": "Leaf photo", "sensor": "Sensors", "rag": "Knowledge base + LLM"}
            factors = [f"{names[k]}: {fused.used[k]:.2f}, weight {fused.weights[k]:.2f}" for k in fused.used]
            factors += [f"{names[k]}: not used" for k in fused.missing]
            components = {
                "scores": fused.used, "weights": fused.weights, "contributions": fused.contributions,
                "missing": fused.missing, "default_weights": DEFAULT_WEIGHTS, "provisional_weights": True,
                "details": details,
            }

        record = DiseaseRiskPrediction(
            plant_id=req.plant_id, crop_id=req.crop_id, risk_score=score, risk_level=level,
            contributing_factors=factors, cv_prediction_id=req.cv_prediction_id,
            sensor_reading_id=req.sensor_reading_id, model_version=FUSION_VERSION, model_status=status,
            feature_importances=None, components=components, timestamp=datetime.now(timezone.utc),
        )
        self.db.add(record)
        await self.db.commit()
        await self.db.refresh(record)
        return to_response(record)
