from __future__ import annotations

import json
from pathlib import Path

import pytest

from resume_mcp import store


def test_profile_path_env_override(monkeypatch, tmp_path):
    target = tmp_path / "custom" / "p.json"
    monkeypatch.setenv("RESUME_PROFILE_PATH", str(target))
    assert store.profile_path() == target


def test_profile_path_xdg(monkeypatch, tmp_path):
    monkeypatch.delenv("RESUME_PROFILE_PATH", raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert store.profile_path() == tmp_path / "resume-mcp" / "profile.json"


def test_profile_path_default_home(monkeypatch):
    monkeypatch.delenv("RESUME_PROFILE_PATH", raising=False)
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    assert store.profile_path() == Path.home() / ".config" / "resume-mcp" / "profile.json"


def test_load_missing_returns_skeleton(tmp_path):
    p = tmp_path / "nope.json"
    data = store.load(p)
    assert data["schema_version"] == 1
    assert data["experiences"] == []
    assert data["skills"] == {}


def test_save_then_load_roundtrip_atomic(tmp_path):
    p = tmp_path / "nested" / "dir" / "profile.json"
    prof = store.empty_skeleton()
    prof["identity"]["first_name"] = "Ada"
    store.save(prof, p)
    assert p.exists()
    assert not p.with_suffix(p.suffix + ".tmp").exists()  # temp cleaned up
    assert store.load(p)["identity"]["first_name"] == "Ada"
