"""Pack the per-part viewer STLs and parts.json into one models.json for the web viewers.

Run:  python cad/pack_viewer.py              (writes cad/out/viewer/models.json)
      python cad/pack_viewer.py --frontend   (also writes frontend/public/field-unit/models.json)
      python cad/pack_viewer.py --set wiring (writes cad/out/wiring/models.json for wiring_viewer.html)
      python cad/pack_viewer.py --set wiring --frontend   (also frontend/public/hardware/models.json)
"""

import argparse
import base64
import json
from pathlib import Path

# Dashboard copies: the field unit feeds the Overview hero, the bench wiring feeds the Hardware tab
FRONTEND = {"viewer": "field-unit", "wiring": "hardware"}

parser = argparse.ArgumentParser(description="Pack viewer meshes into models.json")
parser.add_argument("--frontend", action="store_true", help="Also copy the bundle into the dashboard's public folder")
parser.add_argument("--set", default="viewer", help="mesh folder under cad/out/: viewer (field unit) or wiring (bench wiring)")
args = parser.parse_args()
VIEWER = Path(__file__).parent / "out" / args.set

parts = json.loads((VIEWER / "parts.json").read_text())
for p in parts:
    p["stl_base64"] = base64.b64encode((VIEWER / p["file"]).read_bytes()).decode("ascii")
bundle = json.dumps(parts)
public = Path(__file__).parent.parent / "frontend" / "public"
targets = [VIEWER / "models.json"] + ([public / FRONTEND[args.set] / "models.json"] if args.frontend else [])
for target in targets:
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(bundle)
    print(f"{target}: {len(parts)} parts, {target.stat().st_size / 1e6:.1f} MB")
