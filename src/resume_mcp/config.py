from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

DEFAULT_CONFIG_PATH = Path.home() / ".resume-agent" / "config.json"


@dataclass
class Config:
    profile_path: Path
    resume_tex_path: Path
    templates_dir: Path
    data_dir: Path
    output_dir: Path

    @classmethod
    def load(cls, config_path: Path | None = None) -> "Config":
        config_path = config_path or Path(
            os.environ.get("RESUME_CONFIG_PATH", str(DEFAULT_CONFIG_PATH))
        )
        data: dict = {}
        if config_path.exists():
            try:
                data = json.loads(config_path.read_text())
            except json.JSONDecodeError:
                data = {}

        repo_root = Path(__file__).resolve().parents[2]

        def resolve(env_key: str, json_key: str, default: Path) -> Path:
            value = os.environ.get(env_key) or data.get(json_key)
            return Path(value).expanduser().resolve() if value else default

        return cls(
            profile_path=resolve(
                "RESUME_PROFILE_PATH", "profile_path",
                repo_root / "samples" / "profile.json",
            ),
            resume_tex_path=resolve(
                "RESUME_TEX_PATH", "resume_tex_path",
                repo_root / "samples" / "templates" / "master.tex",
            ),
            templates_dir=resolve(
                "RESUME_TEMPLATES_DIR", "templates_dir",
                repo_root / "samples" / "templates",
            ),
            data_dir=resolve(
                "RESUME_DATA_DIR", "data_dir",
                repo_root / "data",
            ),
            output_dir=resolve(
                "RESUME_OUTPUT_DIR", "output_dir",
                repo_root / "output",
            ),
        )

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)
