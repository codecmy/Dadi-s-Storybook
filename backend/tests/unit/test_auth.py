from src.common import auth


def event_with_sub(sub: str):
    return {
        "requestContext": {
            "authorizers": {"jwt": {"claims": {"sub": sub, "email": "x@example.com"}}}
        }
    }


def test_require_user_extracts_cognito_sub():
    sub, email = auth.require_user(event_with_sub("user-123"))
    assert sub == "user-123"
    assert email == "x@example.com"


def test_require_user_rejects_missing_token():
    try:
        auth.require_user({"requestContext": {}})
    except PermissionError:
        return
    raise AssertionError("Expected PermissionError")


def test_is_owner_checks_story_owner_sub():
    event = event_with_sub("user-123")
    assert auth.is_owner(event, {"ownerSub": "user-123"}) is True
    assert auth.is_owner(event, {"ownerSub": "someone-else"}) is False
