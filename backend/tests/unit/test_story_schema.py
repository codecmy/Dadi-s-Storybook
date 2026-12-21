import pytest

from src.common.prompts import normalize_story


def test_normalize_story_builds_sequential_pages():
    data = {
        "title": "Sardi",
        "language": "hinglish",
        "pages": [
            {"text": "Page one", "narrationText": "One", "sceneTitle": "First"},
            {"text": "Page two"},
        ],
        "originalQuotes": ["Waise hi!", "  "],
    }
    story = normalize_story(data, {"grandmotherName": "Dadi"}, max_pages=6)
    assert story["title"] == "Sardi"
    assert [p["pageNum"] for p in story["pages"]] == [1, 2]
    assert story["pages"][0]["narrationText"] == "One"
    assert story["pages"][1]["narrationText"] == "Page two"
    assert story["originalQuotes"] == ["Waise hi!"]


def test_normalize_story_rejects_empty_pages():
    with pytest.raises(ValueError):
        normalize_story({"pages": []}, {}, max_pages=6)
