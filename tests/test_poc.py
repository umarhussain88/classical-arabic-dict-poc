"""Automated POC verification & 50-query Classical Arabic evaluation benchmark."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app, engine
from etl.translit import perseus_lemma_to_latin, perseus_to_arabic

EVAL_PATH = Path(__file__).resolve().parent / "eval_queries.json"


def test_perseus_transliteration_accuracy() -> None:
    assert perseus_to_arabic("katabahu") == "كَتَبَهُ"
    assert perseus_to_arabic("naSarahu") == "نَصَرَهُ"
    assert perseus_to_arabic("takaAotaba") == "تَكَاتَبَ"
    assert perseus_to_arabic("kutubiY~N") == "كُتُبِيٌّ"
    assert perseus_to_arabic("jaA='atohu kitaAbiY faA@HotaqarahaA") == "جَاءَتْهُ كِتَابِي فَاحْتَقَرَهَا"

    acad, keys = perseus_lemma_to_latin("naSarahu")
    assert acad == "naṣara"
    assert "nasara" in keys
    assert "na sa ra" in keys


def test_phonetic_prefix_and_prominence_ranking() -> None:
    res_na = engine.search("na", limit=10)
    assert len(res_na["results"]) == 10
    assert all(r["prominence_score"] >= 75.0 for r in res_na["results"])
    roots_na = [r["root_ar"] for r in res_na["results"]]
    assert "نصر" in roots_na or "نظر" in roots_na

    res_nas = engine.search("nas", limit=5)
    assert "نصر" in [r["root_ar"] for r in res_nas["results"][:3]]

    res_nasara = engine.search("na sa ra", limit=5)
    assert res_nasara["results"][0]["root_ar"] == "نصر"


def test_golden_50_query_benchmark() -> None:
    queries = json.loads(EVAL_PATH.read_text(encoding="utf-8"))
    assert len(queries) == 50

    top1_hits = 0
    for item in queries:
        res = engine.search(item["query"], limit=3)
        got = [r["root_ar"] for r in res["results"]]
        assert item["expected_root"] in got, (
            f"Query {item['query']!r} ({item['category']}) failed: "
            f"expected {item['expected_root']} in {got}"
        )
        if got and got[0] == item["expected_root"]:
            top1_hits += 1

    assert top1_hits >= 47, f"Expected >= 47/50 Top-1 accuracy, got {top1_hits}/50"


def test_api_endpoints_and_security_headers() -> None:
    client = TestClient(app)

    r_stats = client.get("/api/stats")
    assert r_stats.status_code == 200
    stats_json = r_stats.json()
    assert stats_json["total_roots"] > 12000
    assert stats_json["taj_roots"] > 11000
    assert "default-src 'self'" in r_stats.headers["content-security-policy"]
    assert r_stats.headers["x-content-type-options"] == "nosniff"

    r_root = client.get("/api/root/نصر")
    assert r_root.status_code == 200
    body = r_root.json()
    assert body["summary"]["root_ar"] == "نصر"
    assert len(body["lane_groups"]) >= 1
    assert len(body["lisan_entries"]) >= 1
    assert len(body["taj_entries"]) >= 1
    assert "archive.org/details/" in body["pdf_links"]["lane"]["pdf_url"]
    assert "/mode/1up" in body["pdf_links"]["lane"]["pdf_url"]
    assert "archive.org/details/" in body["pdf_links"]["lisan"]["pdf_url"]
    assert "archive.org/details/" in body["pdf_links"]["taj"]["pdf_url"]
