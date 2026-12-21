from src.pipeline import illustrate_step, narrate_step


def test_illustrate_map_path_processes_only_event_page(monkeypatch):
    calls = []

    monkeypatch.setattr(illustrate_step, "_metadata_for", lambda sid, meta: {"grandmotherName": "Dadi"})

    def fake_generate(sid, page, meta):
        calls.append((sid, page["pageNum"]))
        return f"stories/{sid}/images/page-{page['pageNum']:02d}.png"

    monkeypatch.setattr(illustrate_step, "generate_page_image", fake_generate)

    out = illustrate_step.handler(
        {
            "storyId": "story-1",
            "metadata": {"grandmotherName": "Dadi"},
            "page": {"pageNum": 3, "text": "Third page"},
        }
    )

    assert calls == [("story-1", 3)]
    assert out["pageNum"] == 3
    assert out["imageKey"].endswith("page-03.png")


def test_illustrate_direct_path_processes_all_pages(monkeypatch):
    story = {"pages": [{"pageNum": 1}, {"pageNum": 2}]}
    calls = []

    monkeypatch.setattr(illustrate_step, "_metadata_for", lambda sid, meta: {})
    monkeypatch.setattr(illustrate_step.db, "get_story", lambda sid: story)
    monkeypatch.setattr(illustrate_step.db, "set_status", lambda *a, **k: None)

    def fake_generate(sid, page, meta):
        calls.append(page["pageNum"])
        return "key"

    monkeypatch.setattr(illustrate_step, "generate_page_image", fake_generate)

    out = illustrate_step.handler({"storyId": "story-1"})

    assert calls == [1, 2]
    assert out["imageKeys"] == ["key", "key"]


def test_narrate_map_path_processes_only_event_page(monkeypatch):
    story = {
        "storyId": "story-1",
        "pages": [{"pageNum": 1}, {"pageNum": 2}, {"pageNum": 3}],
        "languageHint": "hi-IN",
    }
    calls = []

    monkeypatch.setattr(narrate_step.db, "get_story", lambda sid: story)
    monkeypatch.setattr(narrate_step.db, "set_status", lambda *a, **k: None)

    def fake_synth(sid, page, language):
        calls.append((sid, page["pageNum"]))
        return f"stories/{sid}/narration/page-{page['pageNum']:02d}.mp3"

    monkeypatch.setattr(narrate_step, "synthesize_page", fake_synth)

    out = narrate_step.handler({"storyId": "story-1", "page": {"pageNum": 2, "text": "Second page"}})

    assert calls == [("story-1", 2)]
    assert out["pageNum"] == 2
    assert out["audioKey"].endswith("page-02.mp3")


def test_narrate_direct_path_processes_all_pages(monkeypatch):
    story = {
        "storyId": "story-1",
        "pages": [{"pageNum": 1}, {"pageNum": 2}],
        "languageHint": "en-IN",
    }
    calls = []

    monkeypatch.setattr(narrate_step.db, "get_story", lambda sid: story)
    monkeypatch.setattr(narrate_step.db, "set_status", lambda *a, **k: None)

    def fake_synth(sid, page, language):
        calls.append(page["pageNum"])
        return "key"

    monkeypatch.setattr(narrate_step, "synthesize_page", fake_synth)

    out = narrate_step.handler({"storyId": "story-1"})

    assert calls == [1, 2]
    assert out["audioKeys"] == ["key", "key"]
