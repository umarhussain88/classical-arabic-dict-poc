"""Automated POC verification & Classical Arabic evaluation benchmark."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app, engine
from etl.translit import perseus_lemma_to_latin, perseus_to_arabic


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
    # Typing 'na' must surface high-prominence classical roots (prominence >= 75), never obscure stubs
    res_na = engine.search("na", limit=10)
    assert len(res_na["results"]) == 10
    assert all(r["prominence_score"] >= 75.0 for r in res_na["results"])
    roots_na = [r["root_ar"] for r in res_na["results"]]
    assert "نصر" in roots_na or "نظر" in roots_na

    # Typing 'nas' or 'na sa ra' must place نصر (naṣara) in top 2 / #1
    res_nas = engine.search("nas", limit=5)
    assert "نصر" in [r["root_ar"] for r in res_nas["results"][:3]]

    res_nasara = engine.search("na sa ra", limit=5)
    assert res_nasara["results"][0]["root_ar"] == "نصر"


def test_romanized_wazn_search() -> None:
    assert engine.search("istdaraba", limit=3)["results"][0]["root_ar"] == "ضرب"
    assert engine.search("ifdaraba", limit=3)["results"][0]["root_ar"] == "ضرب"
    assert engine.search("istaghfara", limit=3)["results"][0]["root_ar"] == "غفر"
    assert engine.search("maktub", limit=3)["results"][0]["root_ar"] == "كتب"
    assert engine.search("inkasara", limit=3)["results"][0]["root_ar"] == "كسر"


def test_english_reverse_lookup() -> None:
    assert engine.search("help", limit=3)["results"][0]["root_ar"] == "نصر"
    assert engine.search("write", limit=3)["results"][0]["root_ar"] == "كتب"
    assert engine.search("door", limit=3)["results"][0]["root_ar"] == "بوب"
    assert engine.search("baab", limit=3)["results"][0]["root_ar"] == "بوب"
    assert engine.search("kitaab", limit=3)["results"][0]["root_ar"] == "كتب"
    forgive_top3 = [r["root_ar"] for r in engine.search("forgive", limit=3)["results"]]
    assert "غفر" in forgive_top3


def test_classical_arabic_morphology_benchmark() -> None:
    golden_queries = {
        "يستغفرون": "غفر",
        "مكتوب": "كتب",
        "استقام": "قوم",
        "ميثاق": "وثق",
        "اتّقى": "وقي",
        "اصطبر": "صبر",
        "مفاتيح": "فتح",
        "كتائب": "كتب",
        "قالوا": "قول",
        "رمى": "رمي",
        "شدّوا": "شدد",
        "أخذناهم": "أخذ",
        "الصلاة": "صلو",
        "الزكاة": "زكو",
        "يتكاتبون": "كتب",
        "انكسار": "كسر",
        "قائل": "قول",
        "تفسير": "فسر",
        "استغفار": "غفر",
        "ميزان": "وزن",
        "المؤمنون": "أمن",
        "يستعدّون": "عدد",
        "جاء": "جيأ",
        "قرآن": "قرأ",
        "قال": "قول",
        "باب": "بوب",
    }
    top1_hits = 0
    for query, expected_root in golden_queries.items():
        res = engine.search(query, limit=3)
        got = [r["root_ar"] for r in res["results"]]
        assert expected_root in got, f"Query {query} failed: expected {expected_root} in {got}"
        if got and got[0] == expected_root:
            top1_hits += 1

    assert top1_hits >= 25, f"Expected >= 25/26 Top-1 accuracy, got {top1_hits}/26"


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
