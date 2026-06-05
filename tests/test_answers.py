from __future__ import annotations

from resume_mcp.answers import get_past_answer, save_answer


def test_empty_returns_none(tmp_path):
    assert get_past_answer(tmp_path, "Why do you want to work here?") is None


def test_save_then_exact_match(tmp_path):
    save_answer(
        tmp_path,
        "Why do you want to work at Acme?",
        "Because Acme builds X which aligns with Y.",
        company="Acme",
    )
    r = get_past_answer(tmp_path, "Why do you want to work at Acme?")
    assert r is not None
    assert r["similarity"] >= 0.99
    assert "X" in r["answer"]


def test_save_then_paraphrased_match(tmp_path):
    save_answer(
        tmp_path,
        "Why do you want to work at Acme?",
        "Because Acme builds X which aligns with Y.",
    )
    r = get_past_answer(tmp_path, "Why are you interested in working at Acme?")
    assert r is not None
    assert r["similarity"] >= 0.75


def test_unrelated_below_threshold(tmp_path):
    save_answer(tmp_path, "What is your biggest strength?", "Pattern recognition.")
    r = get_past_answer(tmp_path, "Describe a time you failed", min_similarity=0.75)
    assert r is None


def test_dedup_updates_in_place(tmp_path):
    a = save_answer(tmp_path, "Why us?", "First answer", company="A")
    b = save_answer(tmp_path, "Why us?", "Second answer", company="B")
    assert a["id"] == b["id"]
    assert b["updated"] is True
    r = get_past_answer(tmp_path, "Why us?")
    assert r["answer"] == "Second answer"
    assert "B" in r["companies"] and "A" in r["companies"]
    assert len(r["used_at"]) == 2
