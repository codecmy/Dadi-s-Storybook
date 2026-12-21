import uuid
from datetime import datetime, timezone
from typing import Any

import boto3
from botocore.exceptions import ClientError

from .config import Config


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _table():
    return boto3.resource("dynamodb", region_name=Config.REGION).Table(Config.STORIES_TABLE)


def new_story_id() -> str:
    return str(uuid.uuid4())


def is_valid_story_id(value: str) -> bool:
    try:
        return str(uuid.UUID(value)) == value
    except Exception:
        return False


def create_story_item(item: dict[str, Any]) -> dict[str, Any]:
    _table().put_item(Item=item, ConditionExpression="attribute_not_exists(storyId)")
    return item


def get_story(story_id: str) -> dict[str, Any] | None:
    res = _table().get_item(Key={"storyId": story_id}, ConsistentRead=True)
    return res.get("Item")


def get_story_by_share_id(share_id: str) -> dict[str, Any] | None:
    from boto3.dynamodb.conditions import Key

    res = _table().query(
        IndexName="ShareIdIndex",
        KeyConditionExpression=Key("shareId").eq(share_id),
        Limit=1,
    )
    items = res.get("Items") or []
    return items[0] if items else None


def list_stories_for_owner(owner_sub: str, limit: int = 50) -> list[dict[str, Any]]:
    from boto3.dynamodb.conditions import Key

    res = _table().query(
        IndexName="OwnerIndex",
        KeyConditionExpression=Key("ownerSub").eq(owner_sub),
        ScanIndexForward=False,
        Limit=limit,
    )
    return list(res.get("Items") or [])


def update_story(story_id: str, updates: dict[str, Any]) -> dict[str, Any]:
    if not updates:
        return get_story(story_id) or {}
    updates = {**updates, "updatedAt": now_iso()}
    names: dict[str, str] = {}
    values: dict[str, Any] = {}
    parts: list[str] = []
    for i, (key, value) in enumerate(updates.items()):
        name_key = f"#n{i}"
        value_key = f":v{i}"
        names[name_key] = key
        values[value_key] = value
        parts.append(f"{name_key} = {value_key}")
    res = _table().update_item(
        Key={"storyId": story_id},
        UpdateExpression="SET " + ", ".join(parts),
        ExpressionAttributeNames=names,
        ExpressionAttributeValues=values,
        ReturnValues="ALL_NEW",
    )
    return res.get("Attributes", {})


def mark_failed(story_id: str, message: str, step: str | None = None) -> dict[str, Any]:
    err = message if not step else f"{step}: {message}"
    # Keep user-facing error short.
    err = err.strip().replace("\n", " ")[:500]
    return update_story(story_id, {"status": "FAILED", "error": err})


def set_status(story_id: str, status: str, **extra: Any) -> dict[str, Any]:
    return update_story(story_id, {"status": status, **extra})


def update_page(story_id: str, page_num: int, updates: dict[str, Any]) -> dict[str, Any]:
    story = get_story(story_id)
    if not story:
        raise KeyError("Story not found")
    pages = list(story.get("pages") or [])
    found = False
    for page in pages:
        if int(page.get("pageNum", -1)) == int(page_num):
            page.update(updates)
            found = True
            break
    if not found:
        raise KeyError("Page not found")
    return update_story(story_id, {"pages": pages})
