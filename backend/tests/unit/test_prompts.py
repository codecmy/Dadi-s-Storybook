from src.common import prompts


def test_structure_prompt_contains_rules_and_metadata():
    prompt = prompts.build_structure_prompt(
        "Dadi ne kaha, sardi mein gajar ka halwa banata tha...",
        {"grandmotherName": "Dadi", "languageHint": "hi-IN", "titleHint": "Halwa"},
        max_pages=5,
    )
    assert "Preserve the grandmother's meaning" in prompt
    assert "Dadi" in prompt
    assert "hi-IN" in prompt
    assert "3 to 5 pages" in prompt
    assert "gajar ka halwa" in prompt


def test_extract_json_object_from_markdown_fence():
    text = 'Here you go:\n```json\n{"title": "X", "pages": []}\n```\nThanks!'
    assert prompts.extract_json_object(text) == {"title": "X", "pages": []}


def test_build_image_prompt_has_style_prefix():
    prompt = prompts.build_image_prompt(
        {"text": "A winter morning", "imagePrompt": "", "pageNum": 1},
        {"grandmotherName": "Dadi"},
    )
    assert prompt.startswith(prompts.STYLE_PREFIX)
    assert "Dadi" in prompt
