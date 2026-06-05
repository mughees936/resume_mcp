from __future__ import annotations

import pytest

from resume_mcp.applications import list_applications, save_application


def test_save_valid(tmp_path):
    r = save_application(
        tmp_path,
        company="Acme",
        role="Senior Engineer",
        url="https://example.com/job/1",
        status="applied",
    )
    assert "id" in r and "created_at" in r


def test_save_invalid_status(tmp_path):
    with pytest.raises(ValueError):
        save_application(tmp_path, "Acme", "Eng", "https://x", "bogus")


def test_filter_by_status(tmp_path):
    save_application(tmp_path, "Acme", "Eng", "u1", "applied")
    save_application(tmp_path, "Beta", "Eng", "u2", "draft")
    save_application(tmp_path, "Gamma", "Eng", "u3", "applied")
    out = list_applications(tmp_path, status="applied")
    assert len(out) == 2
    assert all(it["status"] == "applied" for it in out)


def test_filter_by_company_substring(tmp_path):
    save_application(tmp_path, "Acme Robotics", "Eng", "u1", "applied")
    save_application(tmp_path, "Beta Co", "Eng", "u2", "applied")
    out = list_applications(tmp_path, company="acme")
    assert len(out) == 1
    assert out[0]["company"] == "Acme Robotics"


def test_filter_since(tmp_path):
    save_application(tmp_path, "Acme", "Eng", "u1", "applied")
    out = list_applications(tmp_path, since="1900-01-01T00:00:00")
    assert len(out) == 1
    out2 = list_applications(tmp_path, since="9999-01-01T00:00:00")
    assert out2 == []
