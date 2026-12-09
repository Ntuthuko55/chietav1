"""Role-aware workspace summary using only persisted, implemented resources."""

from fastapi import APIRouter, Query
from sqlalchemy import func, select

from app.api.dependencies import DbSession, OnboardedActor
from app.models.identity import Notification, UserFavourite, UserRecentItem
from app.modules.navigation import NAVIGATION, ROLE_SHORTCUTS, filter_navigation, flatten_navigation
from app.schemas.workspace import DocumentFilter, WorkspaceDocuments
from app.services.workspace import workspace_documents

router = APIRouter(prefix="/workspace", tags=["Application shell"])


@router.get("/summary")
def get_workspace_summary(actor: OnboardedActor, db: DbSession) -> dict[str, object]:
    if "workspace:read" not in actor.permissions:
        from fastapi import HTTPException

        raise HTTPException(
            status_code=403,
            detail={
                "code": "PERMISSION_DENIED",
                "message": "You do not have access to this resource.",
            },
        )
    allowed = filter_navigation(NAVIGATION, actor.permissions)
    flat_allowed = flatten_navigation(allowed)
    item_by_id = {str(item["id"]): item for item in flat_allowed}
    role_names = [role.name for role in actor.roles]
    shortcut_ids = dict.fromkeys(
        shortcut for role_name in role_names for shortcut in ROLE_SHORTCUTS.get(role_name, ())
    )
    shortcuts = [item_by_id[item_id] for item_id in shortcut_ids if item_id in item_by_id]
    favourites = db.scalars(
        select(UserFavourite)
        .where(UserFavourite.user_id == actor.user.id)
        .order_by(UserFavourite.created_at.desc())
    ).all()
    recent = db.scalars(
        select(UserRecentItem)
        .where(UserRecentItem.user_id == actor.user.id)
        .order_by(UserRecentItem.last_accessed_at.desc())
        .limit(8)
    ).all()
    notifications_unread = (
        db.scalar(
            select(func.count(Notification.id)).where(
                Notification.user_id == actor.user.id,
                Notification.read_at.is_(None),
            )
        )
        or 0
    )
    return {
        "display_name": actor.user.display_name,
        "roles": role_names,
        "active_role": next(
            (role.name for role in actor.roles if role.id == actor.session.active_role_id), None
        ),
        "quick_actions": shortcuts,
        "permissions": sorted(actor.permissions),
        "recent_items": [
            {**item_by_id[row.resource_key], "viewed_at": row.last_accessed_at.isoformat()}
            for row in recent
            if row.resource_key in item_by_id
        ],
        "favourites": [
            item_by_id[row.resource_key] for row in favourites if row.resource_key in item_by_id
        ],
        "unread_notifications": int(notifications_unread),
        "empty_state": {
            "recent_items": "Resources you open will appear here.",
            "favourites": "Save permitted navigation items for quick access.",
        },
    }


@router.get("/tasks", response_model=WorkspaceDocuments)
def get_tasks(
    actor: OnboardedActor,
    db: DbSession,
    status: DocumentFilter = "all",
    search: str = Query(default="", max_length=150),
    limit: int = Query(default=8, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> WorkspaceDocuments:
    if "workspace:read" not in actor.permissions:
        from fastapi import HTTPException

        raise HTTPException(
            status_code=403,
            detail={
                "code": "PERMISSION_DENIED",
                "message": "You do not have access to this resource.",
            },
        )
    return workspace_documents(db, actor, status, search, limit, offset)
