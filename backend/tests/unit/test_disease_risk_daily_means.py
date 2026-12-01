"""The sensor risk model was trained on one observation per day, so its input must be daily means."""

from datetime import datetime, timedelta

import pytest

from backend.models.sensor_reading import SensorReading
from backend.services.crop_manager import CropManager
from backend.services.disease_risk_service import DiseaseRiskService


def reading(ts, temp, hum, moist, source="real", plant="plant_01"):
    return SensorReading(device_id="esp32_001", crop_id="tomato", plant_id=plant, temperature=temp,
                         humidity=hum, moisture=moist, ph=7.0, data_source=source, timestamp=ts)


@pytest.mark.asyncio
async def test_daily_means_group_readings_into_24h_windows(test_db_session):
    now = datetime(2026, 12, 2, 9, 0, 0)
    rows = [
        reading(now - timedelta(days=3, hours=1), 99, 99, 99),            # older than 3 days: ignored
        reading(now - timedelta(days=2, hours=2), 20, 90, 40),            # window 2
        reading(now - timedelta(days=1, hours=3), 24, 70, 50),            # window 1
        reading(now - timedelta(days=1, hours=1), 26, 80, 60),            # window 1
        reading(now - timedelta(seconds=10), 28, 50, 10),                 # window 0
        reading(now - timedelta(seconds=5), 30, None, 20),                # window 0, missing humidity
        reading(now - timedelta(seconds=7), 5, 5, 5, source="simulated"),  # other source: ignored
        reading(now - timedelta(seconds=8), 5, 5, 5, plant="plant_02"),    # other plant: ignored
    ]
    anchor = reading(now, 32, 60, 30)
    test_db_session.add_all(rows + [anchor])
    await test_db_session.commit()

    svc = DiseaseRiskService(test_db_session, CropManager())
    days = await svc._daily_means("plant_01", anchor.id)

    assert [d["n_readings"] for d in days] == [1, 2, 3]                   # oldest window first
    assert days[0]["temperature"] == 20 and days[0]["humidity"] == 90
    assert days[1]["temperature"] == 25 and days[1]["humidity"] == 75 and days[1]["moisture"] == 55
    assert days[2]["temperature"] == 30 and days[2]["humidity"] == 55 and days[2]["moisture"] == 20
    assert days[2]["timestamp"] == now


@pytest.mark.asyncio
async def test_daily_means_skip_empty_windows_and_unknown_anchor(test_db_session):
    now = datetime(2026, 12, 2, 9, 0, 0)
    anchor = reading(now, 25, 60, 40)
    test_db_session.add_all([reading(now - timedelta(days=2, hours=5), 22, 85, 45), anchor])
    await test_db_session.commit()

    svc = DiseaseRiskService(test_db_session, CropManager())
    days = await svc._daily_means("plant_01", anchor.id)
    assert [d["n_readings"] for d in days] == [1, 1]                      # window 1 had no readings
    assert await svc._daily_means("plant_01", 999_999) == []
