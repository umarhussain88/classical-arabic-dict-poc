"""Automated POC verification & 50-query Classical Arabic evaluation benchmark."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app, engine
from etl.normalize import resolve_lane_div_roots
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

    # Blind-audit Perseus edge cases: &Ba; hamza expansion, Qurʾānic madda, Persian chīm
    assert perseus_to_arabic("$aAa^a") == "شَأَ"
    assert perseus_to_arabic("H`m=") == "حٰمٓ"
    assert perseus_to_arabic("JaAdaro") == "چَادَرْ"
    assert perseus_to_arabic("laACowrodo") == "لَاجْورْدْ"


def test_lane_root_alignment_and_morphology_edge_cases() -> None:
    known = {"يتم", "ضبو", "ضبي", "حلل", "حل", "أمم", "أم", "طأطأ", "لا", "لألأ"}
    n2l = {k: k for k in known}
    assert resolve_lane_div_roots("ytm &c.", known, n2l) == ["يتم"]
    assert resolve_lane_div_roots("Dbw or DbY", known, n2l) == ["ضبو", "ضبي"]
    assert resolve_lane_div_roots("Hl", known, n2l) == ["حلل"]
    assert resolve_lane_div_roots("Am", known, n2l) == ["أمم"]
    assert resolve_lane_div_roots("TA^", known, n2l) == ["طأطأ"]
    assert resolve_lane_div_roots("lA", known, n2l) == ["لا"]
    assert resolve_lane_div_roots("lA^", known, n2l) == ["لألأ"]

    # Ensure phantom roots from '&c.' / 'or' / 'to' do not exist in built index
    assert "ؤ" not in engine.by_root
    assert "حَلَّ" and engine.search("حَلَّ", limit=3)["results"][0]["root_ar"] == "حلل"
    assert "حلل" in [r["root_ar"] for r in engine.search("انحلت", limit=3)["results"]]
    assert "حسو" in [r["root_ar"] for r in engine.search("حساء", limit=3)["results"]]
    assert "دعو" in [r["root_ar"] for r in engine.search("دعاء", limit=3)["results"]]
    assert "عود" in [r["root_ar"] for r in engine.search("عيدية", limit=3)["results"]]
    assert "شقو" in [r["root_ar"] for r in engine.search("أشقاه", limit=3)["results"]]
    assert "أدي" in [r["root_ar"] for r in engine.search("آدى", limit=3)["results"]]
    assert "صملخ" in [r["root_ar"] for r in engine.search("صمالخ", limit=3)["results"]]
    assert "ضلل" in [r["root_ar"] for r in engine.search("الضالين", limit=3)["results"]]
    assert "زلل" in [r["root_ar"] for r in engine.search("زلزال", limit=3)["results"]]
    assert "وسس" in [r["root_ar"] for r in engine.search("وسواس", limit=3)["results"]]
    assert "حلل" in [r["root_ar"] for r in engine.search("محل", limit=3)["results"]]
    assert engine.search("say", limit=3)["results"][0]["root_ar"] == "قول"
    assert engine.search("qa wa laa", limit=3)["results"][0]["root_ar"] == "قول"
    assert engine.search("qala", limit=3)["results"][0]["root_ar"] == "قول"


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

    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    assert r_health.json()["status"] == "ok"
    assert r_health.json()["roots_loaded"] > 12000

    r_about = client.get("/about")
    assert r_about.status_code == 200
    assert "about-section" in r_about.text

    r_stats = client.get("/api/stats")
    assert r_stats.status_code == 200
    stats_json = r_stats.json()
    assert stats_json["total_roots"] > 12000
    assert stats_json["taj_roots"] > 11000
    assert "default-src 'self'" in r_stats.headers["content-security-policy"]
    assert r_stats.headers["x-content-type-options"] == "nosniff"
    assert "interest-cohort=()" in r_stats.headers["permissions-policy"]
    assert r_stats.headers["cross-origin-opener-policy"] == "same-origin"

    r_root = client.get("/api/root/نصر", headers={"Accept-Encoding": "gzip"})
    assert r_root.status_code == 200
    body = r_root.json()
    assert body["summary"]["root_ar"] == "نصر"
    assert "en_keywords" not in body["summary"]
    assert len(body["lane_groups"]) >= 1
    assert "plain_text" not in body["lane_groups"][0]["entries"][0]
    assert len(body["lisan_entries"]) >= 1
    assert "raw_text" not in body["lisan_entries"][0]
    assert len(body["taj_entries"]) >= 1
    assert "raw_text" not in body["taj_entries"][0]
    assert "archive.org/details/" in body["pdf_links"]["lane"]["pdf_url"]
    assert "/mode/1up" in body["pdf_links"]["lane"]["pdf_url"]
    assert "archive.org/details/" in body["pdf_links"]["lisan"]["pdf_url"]
    assert "archive.org/details/" in body["pdf_links"]["taj"]["pdf_url"]

    # O(1) Buckwalter slug fallback & 404 verification
    r_bw = client.get("/api/root/nSr")
    assert r_bw.status_code == 200
    assert r_bw.json()["summary"]["root_ar"] == "نصر"

    r_404 = client.get("/api/root/nonexistent_xyz")
    assert r_404.status_code == 404


def test_build_manifest_integrity() -> None:
    manifest_path = EVAL_PATH.parent.parent / "data" / "manifest.json"
    assert manifest_path.exists()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["total_roots"] > 12000
    assert len(manifest["artifacts"]["search_index.json"]["sha256"]) == 64
    assert len(manifest["artifacts"]["entries_store.sqlite"]["sha256"]) == 64
