"""Versioned API router."""

from fastapi import APIRouter

from app.api.v1.endpoints.health import router as health_router
from app.api.v1.endpoints.status import router as status_router
from app.api.v1.me import router as me_router
from app.api.v1.navigation import router as navigation_router
from app.api.v1.notifications import router as notifications_router
from app.api.v1.reporting import router as reporting_router
from app.api.v1.search import router as search_router
from app.api.v1.workspace import router as workspace_router
from app.modules.catalogue.router import list_datasets as list_catalogue_datasets
from app.modules.catalogue.router import router as catalogue_router
from app.modules.performance.router import router as performance_router

router = APIRouter(prefix="/api/v1")
router.include_router(health_router)
router.include_router(status_router)
router.include_router(me_router)
router.include_router(notifications_router)
router.include_router(navigation_router)
router.include_router(reporting_router)
router.include_router(search_router)
router.include_router(workspace_router)
router.include_router(catalogue_router)
router.include_router(performance_router)
router.add_api_route(
    "/datasets",
    list_catalogue_datasets,
    methods=["GET"],
    name="list_datasets_compat",
    tags=["Data Catalogue and Ingestion"],
)
