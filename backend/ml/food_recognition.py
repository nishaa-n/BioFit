"""Compatibility wrapper for genuine local vision; no colour/filename classifier."""
from services.upload_analysis import analyze_upload

def recognize(upload,catalogue=None):
    return analyze_upload(upload,catalogue or [])
