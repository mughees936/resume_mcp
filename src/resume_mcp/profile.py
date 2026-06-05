from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_profile(profile_path: Path) -> dict[str, Any]:
    return json.loads(Path(profile_path).read_text())
