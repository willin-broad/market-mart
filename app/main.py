import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import PlainTextResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.database import check_db_connection

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR.parent / "staticfiles"
MEDIA_DIR  = BASE_DIR.parent / "media"


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not check_db_connection():
        logger.error("Database connection failed — check DATABASE_URL")
        raise RuntimeError("Cannot connect to database")
    logger.info("Database OK")
    yield
    logger.info("Shutdown")


def create_app() -> FastAPI:
    cfg = get_settings()
    app = FastAPI(
        title="MarketMart API",
        description="Social marketplace with M-Pesa payments",
        version="3.0.0",
        debug=cfg.DEBUG,
        lifespan=lifespan,
        docs_url="/api/docs" if cfg.DEBUG else None,
        redoc_url="/api/redoc" if cfg.DEBUG else None,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=cfg.ALLOWED_HOSTS)

    MEDIA_DIR.mkdir(exist_ok=True)
    STATIC_DIR.mkdir(exist_ok=True)

    # Uploaded files
    app.mount("/media", StaticFiles(directory=str(MEDIA_DIR)), name="media")

    #Health & Version
    @app.get("/health", tags=["monitoring"])
    async def health():
        """Liveness probe — returns 200 if app and DB are reachable."""
        ok = check_db_connection()
        if not ok:
            return JSONResponse({"status": "error", "db": False}, status_code=503)
        return {"status": "ok", "db": True}

    @app.get("/health/workers", tags=["monitoring"])
    async def worker_health():
        from app.celery_app import celery_app
        try:
            responses = celery_app.control.ping(timeout=1.0)
        except Exception as exc:
            logger.warning("Celery worker health check failed: %s", exc)
            return JSONResponse(
                {"status": "error", "workers": False},
                status_code=503,
            )
        body = {
            "status": "ok" if responses else "error",
            "workers": bool(responses),
            "worker_count": len(responses),
        }
        if not responses:
            return JSONResponse(body, status_code=503)
        return body

    @app.get("/api/version", tags=["monitoring"])
    async def version():
        return {"version": "3.0.0", "name": "MarketMart"}

    @app.get("/robots.txt", include_in_schema=False)
    async def robots() -> PlainTextResponse:
        return PlainTextResponse(
            "User-agent: *\n"
            "Allow: /\n"
            "Disallow: /admin\n"
            "Disallow: /api/\n"
            "Disallow: /#/pay\n"
            "Disallow: /#/waiting\n"
            "Sitemap: /sitemap.xml\n"
        )

    @app.get("/sitemap.xml", include_in_schema=False)
    async def sitemap() -> Response:
        from app.models.marketplace import ListingStatus, Product
        from app.database import SessionLocal

        static_paths = ["/", "/#/faq", "/#/privacy"]
        session = SessionLocal()
        try:
            product_paths = [f"/#/product/{product.id}" for product in session.query(Product.id).filter(Product.status == ListingStatus.active).all()]
        finally:
            session.close()
        urls = "".join(f"<url><loc>{cfg.APP_BASE_URL.rstrip('/')}{path}</loc></url>" for path in static_paths + product_paths)
        return Response(
            content=f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>',
            media_type="application/xml",
        )

    #API Routers
    from app.routers import auth, marketplace, payments, posts, users
    from app.routers import favorites, notifications, reviews, safety, admin, analytics

    app.include_router(auth.router)
    app.include_router(users.router)
    app.include_router(users.messages_router)
    app.include_router(posts.router)
    app.include_router(marketplace.router)
    app.include_router(payments.router)
    app.include_router(payments.seller_router)
    app.include_router(payments.wallet_router)
    app.include_router(favorites.router)
    app.include_router(notifications.router)
    app.include_router(reviews.router)
    app.include_router(safety.router)
    app.include_router(admin.router)
    app.include_router(analytics.router)

    @app.exception_handler(404)
    async def _404(request: Request, exc):
        if request.url.path.startswith("/api/"):
            return JSONResponse({"detail": "Not found"}, status_code=404)
        return JSONResponse({"detail": "Not found"}, status_code=404)

    @app.exception_handler(500)
    async def _500(request: Request, exc):
        logger.exception("Internal server error")
        return JSONResponse({"detail": "Internal server error"}, status_code=500)

    app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="spa")

    return app


app = create_app()
