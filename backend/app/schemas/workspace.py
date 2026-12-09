"""Read-only document activity exposed by the personal workspace."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

DocumentFilter = Literal["all", "pending", "approved", "rejected", "in_progress", "other"]


class WorkspaceDocument(BaseModel):
    id: str
    kind: Literal["document", "upload"]
    name: str
    filename: str
    version: int | None
    status: str
    owner: str
    uploaded_at: datetime
    updated_at: datetime
    data_origin: str
    route: str
    action_label: str


class WorkspaceDocuments(BaseModel):
    items: list[WorkspaceDocument]
    counts: dict[str, int]
    total: int
    limit: int
    offset: int
