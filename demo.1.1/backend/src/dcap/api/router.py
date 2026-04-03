from fastapi import APIRouter

from dcap.api.routes.analysis import router as analysis_router
from dcap.api.routes.collection import router as collection_router
from dcap.api.routes.lineage import router as lineage_router
from dcap.api.routes.storage import router as storage_router
from dcap.api.routes.system import router as system_router

api_router = APIRouter()
api_router.include_router(system_router, tags=["system"])
api_router.include_router(collection_router, tags=["collection"])
api_router.include_router(storage_router, tags=["storage"])
api_router.include_router(analysis_router, tags=["analysis"])
api_router.include_router(lineage_router, tags=["lineage"])
