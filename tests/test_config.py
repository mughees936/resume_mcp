from __future__ import annotations

from pathlib import Path

from resume_mcp.config import Config


def test_profile_path_follows_store_env(monkeypatch, tmp_path):
    target = tmp_path / "me.json"
    monkeypatch.setenv("RESUME_PROFILE_PATH", str(target))
    cfg = Config.load()
    assert cfg.profile_path == target


def test_profile_path_defaults_to_xdg(monkeypatch, tmp_path):
    monkeypatch.delenv("RESUME_PROFILE_PATH", raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    cfg = Config.load()
    assert cfg.profile_path == tmp_path / "resume-mcp" / "profile.json"
