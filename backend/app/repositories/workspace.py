"""Permission-filtered document activity, including uploads not yet submitted."""

from datetime import UTC, date, datetime

from sqlalchemy import String, and_, case, cast, false, func, literal, or_, select, union_all
from sqlalchemy.orm import Session, aliased

from app.api.dependencies import Actor
from app.models.identity import User
from app.modules.catalogue.models import (
    DataOwnerAssignment,
    Dataset,
    DatasetAccessGrant,
    DatasetAuthorisation,
    DatasetFile,
    DatasetVersion,
    UploadSession,
)
from app.modules.performance.models import AppPerformanceRecord


def document_activity(actor: Actor):
    """Match catalogue workflow/approved access; queue-only users get queue links."""
    today = date.today()
    permissions = actor.permissions
    assigned = (
        select(DataOwnerAssignment.id)
        .where(
            DataOwnerAssignment.dataset_id == Dataset.id,
            DataOwnerAssignment.user_id == actor.user.id,
            DataOwnerAssignment.active.is_(True),
        )
        .exists()
    )
    related = or_(
        Dataset.created_by == actor.user.id,
        Dataset.owner_user_id == actor.user.id,
        Dataset.steward_user_id == actor.user.id,
    )
    workflow = or_(
        related if "datasets:upload" in permissions else false(),
        assigned if "datasets:authorize" in permissions else false(),
    )
    latest_version = aliased(DatasetVersion)
    latest_authorisation = (
        select(latest_version.authorisation_id)
        .where(latest_version.dataset_id == Dataset.id)
        .order_by(latest_version.version_number.desc())
        .limit(1)
        .correlate(Dataset)
        .scalar_subquery()
    )
    current = aliased(DatasetAuthorisation)
    approved = (
        select(current.id)
        .where(
            current.id == latest_authorisation,
            current.purpose_id == Dataset.permitted_purpose_id,
            current.status.in_(("approved", "approved_with_conditions")),
            current.valid_from <= today,
            current.valid_until >= today,
        )
        .exists()
    )
    grant = (
        select(DatasetAccessGrant.id)
        .where(
            DatasetAccessGrant.dataset_id == Dataset.id,
            DatasetAccessGrant.user_id == actor.user.id,
            DatasetAccessGrant.purpose_id == Dataset.permitted_purpose_id,
            DatasetAccessGrant.revoked_at.is_(None),
            DatasetAccessGrant.valid_from <= today,
            DatasetAccessGrant.valid_until >= today,
        )
        .exists()
    )
    catalogue = (
        and_(
            Dataset.authorisation_status.in_(("approved", "approved_with_conditions")),
            approved,
            or_(Dataset.sensitivity != "highly_restricted", grant),
        )
        if "datasets:view_approved" in permissions
        else false()
    )
    active_admin = any(
        role.name == "Administrator"
        and (actor.session.active_role_id is None or actor.session.active_role_id == role.id)
        for role in actor.roles
    )
    queue = false()
    if {"datasets:authorization_queue:read", "datasets:authorize"} & permissions:
        queue = DatasetAuthorisation.id.is_not(None)
        if "datasets:authorize" in permissions and not active_admin:
            queue = and_(queue, or_(DatasetAuthorisation.owner_user_id == actor.user.id, assigned))
    can_decide = and_(
        literal("datasets:authorize" in permissions),
        DatasetAuthorisation.status == "pending",
        or_(DatasetAuthorisation.owner_user_id == actor.user.id, assigned),
    )
    origin = (
        select(
            case(
                (
                    func.count(func.distinct(AppPerformanceRecord.data_origin)) == 1,
                    func.min(AppPerformanceRecord.data_origin),
                ),
                else_="UNCLASSIFIED",
            )
        )
        .where(AppPerformanceRecord.source_dataset_version_id == DatasetVersion.id)
        .correlate(DatasetVersion)
        .scalar_subquery()
    )
    status = case(
        (
            and_(
                DatasetAuthorisation.status.in_(("approved", "approved_with_conditions")),
                DatasetAuthorisation.valid_until < today,
            ),
            "expired",
        ),
        else_=func.coalesce(DatasetAuthorisation.status, "not_submitted"),
    )
    version_id = cast(DatasetVersion.id, String)
    queue_route = literal("/catalogue/authorisations?status=all#request-") + cast(
        DatasetAuthorisation.id, String
    )
    owner = aliased(User)
    documents = (
        select(
            version_id.label("id"),
            literal("document").label("kind"),
            Dataset.name.label("name"),
            DatasetVersion.original_filename.label("filename"),
            DatasetVersion.version_number.label("version"),
            status.label("status"),
            owner.display_name.label("owner"),
            DatasetVersion.uploaded_at.label("uploaded_at"),
            func.coalesce(
                DatasetAuthorisation.decided_at,
                DatasetAuthorisation.submitted_at,
                DatasetVersion.uploaded_at,
            ).label("updated_at"),
            origin.label("data_origin"),
            case(
                (can_decide, queue_route),
                (or_(workflow, catalogue), literal("/catalogue/") + cast(Dataset.id, String)),
                else_=queue_route,
            ).label("route"),
            case(
                (can_decide, "Review"),
                (or_(workflow, catalogue), "View document"),
                else_="View request",
            ).label("action_label"),
        )
        .select_from(DatasetVersion)
        .join(Dataset, Dataset.id == DatasetVersion.dataset_id)
        .outerjoin(DatasetAuthorisation, DatasetAuthorisation.id == DatasetVersion.authorisation_id)
        .join(owner, owner.id == Dataset.owner_user_id)
        .where(Dataset.archived_at.is_(None), or_(workflow, catalogue, queue))
    )
    # A submitted file appears once, as a version, never as both a version and a draft.
    linked_version = (
        select(DatasetFile.id)
        .where(
            DatasetFile.upload_session_id == UploadSession.id,
            DatasetFile.dataset_version_id.is_not(None),
        )
        .exists()
    )
    expired = UploadSession.expires_at < datetime.now(UTC)
    uploads = select(
        cast(UploadSession.id, String).label("id"),
        literal("upload").label("kind"),
        UploadSession.original_filename.label("name"),
        UploadSession.original_filename.label("filename"),
        literal(None).label("version"),
        case((expired, "expired_upload"), else_=UploadSession.status).label("status"),
        literal("Not yet assigned").label("owner"),
        UploadSession.created_at.label("uploaded_at"),
        UploadSession.updated_at.label("updated_at"),
        literal("UNCLASSIFIED").label("data_origin"),
        case(
            (expired, "/catalogue/upload?step=1"),
            else_=(
                literal("/catalogue/upload?upload_id=")
                + cast(UploadSession.id, String)
                + literal("&step=")
                + cast(UploadSession.current_step, String)
            ),
        ).label("route"),
        case((expired, "Upload again"), else_="Continue upload").label("action_label"),
    ).where(
        literal("datasets:upload" in permissions),
        UploadSession.uploader_id == actor.user.id,
        UploadSession.status.not_in(("submitted", "cancelled", "expired")),
        ~linked_version,
    )
    return union_all(documents, uploads).subquery()


def fetch_documents(
    db: Session,
    actor: Actor,
    statuses,
    search: str,
    limit: int,
    offset: int,
    excluded_statuses=None,
):
    activity = document_activity(actor)
    statement = select(activity)
    if search:
        # Treat %, _ and the escape character as text, not wildcard instructions.
        value = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        statement = statement.where(
            or_(
                activity.c.name.ilike(f"%{value}%", escape="\\"),
                activity.c.filename.ilike(f"%{value}%", escape="\\"),
            )
        )
    matching = statement.subquery()
    counts = dict(
        db.execute(select(matching.c.status, func.count()).group_by(matching.c.status)).all()
    )
    if excluded_statuses is not None:
        statuses = set(counts) - excluded_statuses
    if statuses is not None:
        statement = statement.where(activity.c.status.in_(statuses))
    total = sum(count for status, count in counts.items() if statuses is None or status in statuses)
    rows = (
        db.execute(
            statement.order_by(activity.c.updated_at.desc(), activity.c.id)
            .limit(limit)
            .offset(offset)
        )
        .mappings()
        .all()
    )
    return rows, counts, total
