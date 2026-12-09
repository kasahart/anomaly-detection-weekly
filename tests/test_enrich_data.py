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

    changed = enrich_data.apply_settings(path, {"1234.5678": "few_shot"})

    saved = json.loads(path.read_text())["categories"][0]["papers"][0]
    assert changed is True
    assert saved["settingId"] == "few_shot"
    assert saved["setting"] == "フューショット"
    assert saved["settingEn"] == "Few-shot"


def test_enrichment_removes_unmatched_free_text_setting(tmp_path):
    path = tmp_path / "week.json"
    paper = _complete_paper(setting="エッジデバイス上での監視・診断", settingEn="Edge monitoring")
    path.write_text(json.dumps({"categories": [{"papers": [paper]}]}))

    enrich_data.apply_settings(path, {"1234.5678": None})

    saved = json.loads(path.read_text())["categories"][0]["papers"][0]
    assert saved["settingId"] is None
    assert "setting" not in saved and "settingEn" not in saved


def test_enrichment_keeps_existing_normalized_setting(tmp_path):
    path = tmp_path / "week.json"
    paper = _complete_paper(settingId="zero_shot", setting="ゼロショット", settingEn="Zero-shot")
    path.write_text(json.dumps({"categories": [{"papers": [paper]}]}))

    enrich_data.apply_settings(path, {"1234.5678": "supervised"})

    saved = json.loads(path.read_text())["categories"][0]["papers"][0]
    assert saved["settingId"] == "zero_shot"
    assert saved["setting"] == "ゼロショット"


def test_settings_prompt_lists_learning_settings():
    prompt = enrich_data.build_settings_prompt([{"id": "1", "title": "T", "abstract": "A"}])
    assert "{{settings}}" not in prompt
    assert "- zero_shot: Zero-shot" in prompt


def test_apply_settings_skips_papers_without_a_result(tmp_path):
    path = tmp_path / "week.json"
    paper = _complete_paper(setting="自由記述")
    path.write_text(json.dumps({"categories": [{"papers": [paper]}]}))

    assert enrich_data.apply_settings(path, {}) is False

    saved = json.loads(path.read_text())["categories"][0]["papers"][0]
    assert "settingId" not in saved and saved["setting"] == "自由記述"


class _FakeCompletions:
    def __init__(self, contents):
        self.contents = list(contents)
        self.calls = 0

    def create(self, **kwargs):
        self.calls += 1
        content = self.contents.pop(0)
        message = type("M", (), {"content": content})()
        return type("R", (), {"choices": [type("C", (), {"message": message})()]})()


def _fake_client(contents):
    completions = _FakeCompletions(contents)
    chat = type("Chat", (), {"completions": completions})()
    return type("Client", (), {"chat": chat})(), completions


def test_fetch_settings_batch_retries_invalid_json_and_filters_ids(monkeypatch):
    monkeypatch.setattr(enrich_data, "wait_for_next_request", lambda *a: None)
    client, completions = _fake_client([
        '{"1234.5678": "zero_sh',
        '{"1234.5678": "zero_shot", "9999.0000": "supervised", "1111.2222": 3}',
    ])
    papers = [{"id": "1234.5678v1", "title": "T", "abstract": "A"}]

    result, _ = enrich_data.fetch_settings_batch(client, papers, None)

    assert completions.calls == 2
    assert result == {"1234.5678": "zero_shot"}


def test_fetch_settings_batch_waits_before_every_attempt(monkeypatch):
    waits = []
    monkeypatch.setattr(enrich_data, "wait_for_next_request", lambda last, interval: waits.append(interval))
    client, _ = _fake_client(["not json"] * 10)

    result, _ = enrich_data.fetch_settings_batch(client, [{"id": "1", "title": "T", "abstract": "A"}], None)

    assert result == {}
    _, cfg = enrich_data.get_ai_config(enrich_data.SETTINGS)
    assert len(waits) == int(cfg["retry_max"])


def test_arxiv_request_interval_honours_terms_of_use():
    assert enrich_data.ARXIV_REQUEST_INTERVAL >= 3.0


def test_arxiv_calls_are_spaced_by_request_interval(monkeypatch):
    now = [100.0]
    sleeps = []

    def sleep(seconds):
        sleeps.append(seconds)
        now[0] += seconds

    monkeypatch.setattr(enrich_data, "_last_arxiv_request", None)
    enrich_data.wait_for_arxiv_slot(clock=lambda: now[0], sleep=sleep)
    now[0] += 1.0  # other metadata APIs ran in between
    enrich_data.wait_for_arxiv_slot(clock=lambda: now[0], sleep=sleep)
    now[0] += 5.0
    enrich_data.wait_for_arxiv_slot(clock=lambda: now[0], sleep=sleep)

    assert sleeps == [enrich_data.ARXIV_REQUEST_INTERVAL - 1.0]


def test_enrichment_waits_before_each_arxiv_request(tmp_path, monkeypatch):
    events = []
    monkeypatch.setattr(enrich_data, "wait_for_arxiv_slot", lambda: events.append("wait"))

    def offline_urlopen(request, *args, **kwargs):
        if "export.arxiv.org" in request.full_url:
            events.append("arxiv")
        raise OSError("offline")

    monkeypatch.setattr(enrich_data.urllib.request, "urlopen", offline_urlopen)
    monkeypatch.setattr(enrich_data.time, "sleep", lambda _s: None)
    papers = [{"id": f"2601.0000{i}", "upvotes": None, "projectPage": None, "citationCount": None}
              for i in range(2)]
    path = tmp_path / "week.json"
    path.write_text(json.dumps({"categories": [{"papers": papers}]}))

    enrich_data.enrich_file(path, {})

    assert events == ["wait", "arxiv", "wait", "arxiv"]
