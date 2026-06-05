from __future__ import annotations

import json
from pathlib import Path

import pytest


SAMPLE_PROFILE = Path(__file__).resolve().parents[1] / "samples" / "profile.json"


@pytest.fixture
def profile() -> dict:
    return json.loads(SAMPLE_PROFILE.read_text())
