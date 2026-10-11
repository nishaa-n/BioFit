"""Compatibility entry point. New food IDs are assigned in data/catalogue.json.

Never enumerate or derive numeric food IDs from array order on application startup.
The legacy base rows remain in the same catalogue with their original IDs.
"""
import json
from pathlib import Path

def expanded_catalogue():
    root=Path(__file__).resolve().parents[2]/'data'
    base_ids={food['id'] for food in json.loads((root/'foods.json').read_text())}
    return [food for food in json.loads((root/'catalogue.json').read_text()) if food['id'] not in base_ids]
