from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import ai, auth, catalog, orders
from app.core.config import get_settings
from app.core.errors import BusinessError


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, version="1.0.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.exception_handler(BusinessError)
    def business_error(_: Request, exc: BusinessError):
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})

    @app.get("/api/health", tags=["meta"])
    def health():
        return {"status": "ok", "llm_provider": settings.llm_provider}

    for router in (auth.router, catalog.router, orders.router, ai.router):
        app.include_router(router)
    return app


app = create_app()
