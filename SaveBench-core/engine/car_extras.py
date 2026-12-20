# SaveBench - Copyright (C) 2026 SaveBench contributors
# Based on Astra XO by JazzBuzz (https://github.com/jazzbuzz/astraxo-gta6-save-editor) - GNU GPL v3; see NOTICE-ASTRAXO.
"""Read-only lookup helpers for Astra XO vehicle wraps, stance, geometry, and wear-proof fact tables."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).resolve().parent / 'astraxo_data'


@lru_cache(maxsize=8)
def _load_table(name: str) -> dict[str, Any]:
    path = DATA_DIR / name
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding='utf-8'))


def _query_val(query: dict[str, Any] | None, key: str, default: str = '') -> str:
    if not query:
        return default
    raw = query.get(key, default)
    if isinstance(raw, list):
        raw = raw[0] if raw else default
    return str(raw or default).strip()


def _match_keys(mapping: dict[str, Any], needle: str, limit: int = 50) -> dict[str, Any]:
    q = needle.strip().lower()
    if not q:
        keys = list(mapping.keys())[:limit]
    else:
        keys = [k for k in mapping.keys() if q in str(k).lower()][:limit]
    return {k: mapping[k] for k in keys}


def get_wraps(query: dict[str, Any] | None = None) -> dict[str, Any]:
    data = _load_table('wraps.json')
    if not data:
        return {'ok': False, 'error': 'table_missing', 'detail': 'wraps.json is not present.'}
    q = _query_val(query, 'q') or _query_val(query, 'car') or _query_val(query, 'model')
    limit = max(1, min(200, int(_query_val(query, 'limit', '40') or '40')))
    cars = data.get('cars') or {}
    matched = _match_keys(cars, q, limit=limit) if isinstance(cars, dict) else {}
    return {
        'ok': True,
        'format': data.get('format'),
        'totalCars': len(cars) if isinstance(cars, dict) else 0,
        'places': data.get('places') or [],
        'finishes': data.get('finishes') or [],
        'query': q,
        'count': len(matched),
        'cars': matched,
        'items': [{'car': k, 'entries': v} for k, v in matched.items()],
    }


def get_stance(query: dict[str, Any] | None = None) -> dict[str, Any]:
    data = _load_table('stance.json')
    if not data:
        return {'ok': False, 'error': 'table_missing', 'detail': 'stance.json is not present.'}
    q = _query_val(query, 'q') or _query_val(query, 'car') or _query_val(query, 'model')
    limit = max(1, min(200, int(_query_val(query, 'limit', '40') or '40')))
    gaps = data.get('gaps') or {}
    matched_gaps = _match_keys(gaps, q, limit=limit) if isinstance(gaps, dict) else {}
    return {
        'ok': True,
        'format': data.get('format'),
        'places': data.get('places') or [],
        'steps': data.get('steps') or [],
        'names': data.get('names') or {},
        'totalGaps': len(gaps) if isinstance(gaps, dict) else 0,
        'query': q,
        'count': len(matched_gaps),
        'gaps': matched_gaps,
        'items': [{'car': k, 'gap': v} for k, v in matched_gaps.items()],
    }


def get_geometry(query: dict[str, Any] | None = None) -> dict[str, Any]:
    data = _load_table('car_geometry.json')
    if not data:
        return {'ok': False, 'error': 'table_missing', 'detail': 'car_geometry.json is not present.'}
    q = _query_val(query, 'q') or _query_val(query, 'car') or _query_val(query, 'model')
    limit = max(1, min(200, int(_query_val(query, 'limit', '40') or '40')))
    cars = data.get('cars') or {}
    matched = _match_keys(cars, q, limit=limit) if isinstance(cars, dict) else {}
    return {
        'ok': True,
        'format': data.get('format'),
        'units': data.get('units'),
        'rules': data.get('rules') or {},
        'totalCars': len(cars) if isinstance(cars, dict) else 0,
        'query': q,
        'count': len(matched),
        'cars': matched,
        'items': [{'car': k, 'geometry': v} for k, v in matched.items()],
    }


def get_wear_proof(query: dict[str, Any] | None = None) -> dict[str, Any]:
    data = _load_table('wear_proof.json')
    if not data:
        return {'ok': False, 'error': 'table_missing', 'detail': 'wear_proof.json is not present.'}
    q = _query_val(query, 'q') or _query_val(query, 'model')
    limit = max(1, min(200, int(_query_val(query, 'limit', '50') or '50')))
    models = data.get('models') or {}
    matched = _match_keys(models, q, limit=limit) if isinstance(models, dict) else {}
    return {
        'ok': True,
        'downloads': data.get('downloads'),
        'totalModels': len(models) if isinstance(models, dict) else 0,
        'query': q,
        'count': len(matched),
        'models': matched,
        'items': [{'model': k, 'proof': v} for k, v in matched.items()],
    }
