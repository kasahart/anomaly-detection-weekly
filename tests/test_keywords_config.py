import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from fetch_papers import KEYWORDS, assign_category, build_query, keyword_match


def paper(title: str, abstract: str = "") -> dict:
    return {"title": title, "abstract": abstract}


def test_domain_ids_are_unique_and_described():
    ids = [cat["id"] for cat in KEYWORDS["ui_categories"]]
    assert len(ids) == len(set(ids))
    assert "other" not in ids
    for cat in KEYWORDS["ui_categories"]:
        for field in ("label", "labelEn", "color", "description", "descriptionEn"):
            assert cat.get(field), (cat["id"], field)


def test_query_terms_cover_every_include_keyword():
    """Every locally included paper must be retrievable by the server-side query."""
    terms = [t.lower() for t in KEYWORDS["query_terms"]]
    for kw in KEYWORDS["include"]:
        normalized = kw.lower().replace("-", " ")
        assert any(term in normalized for term in terms), kw


def test_query_restricts_categories_and_terms():
    query = build_query()
    assert "cat:cs.CV" in query and "cat:eess.AS" in query
    assert 'abs:"anomaly detection"' in query


def test_cross_domain_papers_are_included_and_assigned():
    cases = {
        "Unsupervised Anomalous Sound Detection under Domain Shift for DCASE": "acoustic",
        "Bearing Fault Diagnosis from Vibration Signals with Contrastive Learning": "acoustic",
        "Weakly Supervised Video Anomaly Detection with Vision-Language Priors": "video",
        "Zero-Shot Industrial Anomaly Detection on MVTec AD and VisA": "image",
        "Few-shot Surface Defect Detection for Steel Strips": "image",
        "Multivariate Time Series Anomaly Detection for Spacecraft Telemetry": "timeseries",
        "Graph Anomaly Detection with Spectral Filters": "structured",
        "Log Anomaly Detection with Large Language Models": "structured",
        "A Theory of Out-of-Distribution Detection for Deep Classifiers": "general",
    }
    for title, category in cases.items():
        p = paper(title)
        assert keyword_match(p, KEYWORDS["include"], KEYWORDS["exclude"]), title
        assert assign_category(p, KEYWORDS["ui_categories"]) == category, title


def test_domain_keywords_match_only_at_word_start():
    p = paper("Novelty detection for unsoundness checks")
    assert assign_category(p, [{"id": "a", "keywords": ["sound"]}]) == "other"


def test_unrelated_paper_is_not_included():
    p = paper("Timestamped Hindi speech transcription using Whisper")
    assert not keyword_match(p, KEYWORDS["include"], KEYWORDS["exclude"])


def test_learning_settings_are_unique_and_labeled():
    settings = KEYWORDS["learning_settings"]
    ids = [s["id"] for s in settings]
    assert len(ids) == len(set(ids))
    for s in settings:
        for field in ("label", "labelEn", "descriptionEn"):
            assert s.get(field), (s["id"], field)
