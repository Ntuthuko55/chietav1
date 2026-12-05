"""Search for authorised navigation and implemented commands only."""

from typing import Literal

from fastapi import APIRouter, Query

from app.api.dependencies import OnboardedActor
from app.modules.navigation import NAVIGATION, filter_navigation, flatten_navigation

router = APIRouter(prefix="/search", tags=["Application shell"])


@router.get("")
def search(
    actor: OnboardedActor,
    query: str = Query(min_length=1, max_length=80),
    category: Literal[
        "all",
        "datasets",
        "indicators",
        "dashboards",
        "analyses",
        "glossary",
        "people",
        "commands",
    ] = "all",
) -> dict[str, object]:
    if "search:read" not in actor.permissions:
        from fastapi import HTTPException

        raise HTTPException(
            status_code=403,
            detail={
                "code": "PERMISSION_DENIED",
                "message": "You do not have access to this resource.",
            },
        )
    # Business records are not part of Phase 2; never fabricate results for those categories.
    if category not in {"all", "commands"}:
        return {"query": query, "category": category, "items": [], "has_source": False}
    visible = flatten_navigation(filter_navigation(NAVIGATION, actor.permissions))
    match = query.casefold().strip()
    items = [
        {
            "id": item["id"],
            "screen_id": item["screen_id"],
            "label": item["label"],
            "route": item["route"],
            "icon": item["icon"],
            "type": "navigation",
            "status": item["status"],
        }
        for item in visible
        if match in str(item["label"]).casefold()
        and (category == "all" or item["status"] == "implemented")
    ]
    return {"query": query, "category": category, "items": items[:20], "has_source": True}
