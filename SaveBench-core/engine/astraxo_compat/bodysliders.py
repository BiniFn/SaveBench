# SaveBench shim adapting Save Garage v1.66.0 engine/bodysliders.json to Astra XO's sgx164.bodysliders interface.
import json
from pathlib import Path

_PATH = Path(__file__).resolve().parent.parent / 'bodysliders.json'
DATA = json.loads(_PATH.read_text(encoding='utf-8'))
if isinstance(DATA, dict):
    DATA.setdefault('sliders', [])
    DATA.setdefault('layers', {})
