"""FastAPI routers for the fraud investigation system."""

from app.api.cases import router as cases_router
from app.api.dashboard import router as dashboard_router
from app.api.data import router as data_router
from app.api.knowledge import router as knowledge_router
from app.api.system import router as system_router
from app.api.uploads import router as uploads_router
from app.api.workflow import router as workflow_router

ROUTERS = [
    cases_router,
    workflow_router,
    data_router,
    knowledge_router,
    uploads_router,
    dashboard_router,
    system_router,
]

__all__ = ["ROUTERS"]
