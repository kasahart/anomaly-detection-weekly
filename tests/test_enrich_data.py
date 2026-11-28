import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

import enrich_data
from enrich_data import AI_FIELDS, BATCH_PROMPT_TMPL


def test_enrichment_prompt_preserves_japanese_task_examples():
    assert "異音検知" in BATCH_PROMPT_TMPL
    assert "外観検査" in BATCH_PROMPT_TMPL
    assert "時系列異常検知" in BATCH_PROMPT_TMPL


def test_enrichment_requests_every_english_analysis_field():
    for field in ("taskEn", "whatEn", "novelEn", "methodEn", "validationEn", "discussionEn"):
        assert field in AI_FIELDS
        assert field in BATCH_PROMPT_TMPL


def test_failed_ai_batch_does_not_mark_fields_complete(monkeypatch):
    monkeypatch.setattr(enrich_data, "SETTINGS", {
        "ai": {"provider": "gemini"},
        "gemini": {"model": "x", "retry_max": 0, "retry_interval": 0},
    })
    paper = {"id": "1234.5678", "title": "Title", "abstract": "Abstract"}
    assert enrich_data.fetch_ai_fields_batch(object(), [paper]) == {"1234.5678": {}}


def test_enrichment_preserves_explicit_null_ai_field(tmp_path):
    path = tmp_path / "week.json"
    paper = {
        "id": "1234.5678",
        "abstract": "Abstract",
        "categories": [],
        "upvotes": None,
        "projectPage": None,
        "citationCount": None,
    }
    path.write_text(json.dumps({"categories": [{"papers": [paper]}]}))

    changed = enrich_data.enrich_file(path, {"1234.5678": {"proposedMethod": None}})

    saved_paper = json.loads(path.read_text())["categories"][0]["papers"][0]
    assert changed is True
    assert "proposedMethod" in saved_paper
    assert saved_paper["proposedMethod"] is None


def test_enrichment_does_not_write_fields_for_empty_failure_result(tmp_path):
    path = tmp_path / "week.json"
    paper = {
        "id": "1234.5678",
        "abstract": "Abstract",
        "categories": [],
        "upvotes": None,
        "projectPage": None,
        "citationCount": None,
    }
    path.write_text(json.dumps({"categories": [{"papers": [paper]}]}))

    changed = enrich_data.enrich_file(path, {"1234.5678": {}})

    saved_paper = json.loads(path.read_text())["categories"][0]["papers"][0]
    assert changed is False
    assert "proposedMethod" not in saved_paper


def _complete_paper(**extra):
    return {
        "id": "1234.5678",
        "abstract": "Abstract",
        "categories": [],
        "upvotes": None,
        "projectPage": None,
        "citationCount": None,
        **extra,
    }


def test_enrichment_replaces_free_text_setting_with_configured_label(tmp_path):
    path = tmp_path / "week.json"
    paper = _complete_paper(setting="few-shotで学習", settingEn="few-shot")
    path.write_text(json.dumps({"categories": [{"papers": [paper]}]}))

    changed = enrich_data.enrich_file(path, {"1234.5678": {"setting": "few_shot"}})

    saved = json.loads(path.read_text())["categories"][0]["papers"][0]
    assert changed is True
    assert saved["settingId"] == "few_shot"
    assert saved["setting"] == "フューショット"
    assert saved["settingEn"] == "Few-shot"


def test_enrichment_removes_unmatched_free_text_setting(tmp_path):
    path = tmp_path / "week.json"
    paper = _complete_paper(setting="エッジデバイス上での監視・診断", settingEn="Edge monitoring")
    path.write_text(json.dumps({"categories": [{"papers": [paper]}]}))

    enrich_data.enrich_file(path, {"1234.5678": {"setting": None}})

    saved = json.loads(path.read_text())["categories"][0]["papers"][0]
    assert saved["settingId"] is None
    assert "setting" not in saved and "settingEn" not in saved


def test_enrichment_keeps_existing_normalized_setting(tmp_path):
    path = tmp_path / "week.json"
    paper = _complete_paper(settingId="zero_shot", setting="ゼロショット", settingEn="Zero-shot")
    path.write_text(json.dumps({"categories": [{"papers": [paper]}]}))

    enrich_data.enrich_file(path, {"1234.5678": {"setting": "supervised"}})

    saved = json.loads(path.read_text())["categories"][0]["papers"][0]
    assert saved["settingId"] == "zero_shot"
    assert saved["setting"] == "ゼロショット"


def test_enrichment_prompt_lists_learning_settings():
    prompt = enrich_data.build_batch_prompt([{"id": "1", "title": "T", "abstract": "A"}])
    assert "{{settings}}" not in prompt
    assert "- zero_shot: Zero-shot" in prompt
