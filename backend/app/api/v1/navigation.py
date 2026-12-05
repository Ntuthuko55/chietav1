"""Permission-filtered menu and role catalogue endpoints."""

from fastapi import APIRouter, HTTPException, Query

from app.api.dependencies import OnboardedActor
from app.core.permissions import ROLES
from app.modules.navigation import NAVIGATION, filter_navigation, flatten_navigation

router = APIRouter(prefix="/navigation", tags=["Application shell"])


@router.get("")
def get_navigation(actor: OnboardedActor) -> dict[str, object]:
    if "navigation:read" not in actor.permissions:
        return {"items": [], "message": "No navigation items are assigned to this account."}
    return {"items": filter_navigation(NAVIGATION, actor.permissions)}


@router.get("/access")
def check_navigation_access(
    actor: OnboardedActor,
    path: str = Query(min_length=1, max_length=300),
) -> dict[str, object]:
    visible = flatten_navigation(filter_navigation(NAVIGATION, actor.permissions))
    match = next((item for item in visible if item["route"] == path), None)
    if not match:
        raise HTTPException(
            status_code=403,
            detail={
                "code": "NAVIGATION_ACCESS_DENIED",
                "message": "You do not have access to this application page.",
            },
        )
    return {"permitted": True, "item": match}


@router.get("/roles")
def get_role_catalogue(actor: OnboardedActor) -> list[dict[str, str]]:
    if "roles:read" not in actor.permissions:
        from fastapi import HTTPException

        raise HTTPException(
            status_code=403,
            detail={
                "code": "PERMISSION_DENIED",
                "message": "You do not have access to this resource.",
            },
        )
    return [
        {"code": role.code, "name": role.name, "description": role.description} for role in ROLES
    ]
