"""FastAPI application factory.

``create_app`` accepts optional dependency overrides so tests can inject fakes
and never touch a real model, bucket or queue.
"""

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import select

from ..models import Claim
from . import deps
from .deps import _build_container
from .routers import claims as claims_router

TEMPLATES = Jinja2Templates(directory="src/claims/ui/templates")


def create_app(session_factory=None, store=None, workflow=None, queue=None) -> FastAPI:
    app = FastAPI(
        title="Claims Platform",
        version="0.1.0",
        description="Two-stage MLLM + LLM claims assessment: structured damage findings, "
        "fraud cross-checks against adjuster notes, and an AWS-ready serverless pipeline.",
    )

    container = {}
    if session_factory is not None:
        container["session_factory"] = session_factory
    if store is not None:
        container["store"] = store
    if workflow is not None:
        container["workflow"] = workflow
    if queue is not None:
        container["queue"] = queue
    # Only build the real (model-loading, DB-creating) container for dependencies
    # the caller did not inject. Tests inject all four and must touch nothing real.
    if len(container) < 4:
        container = {**_build_container(), **container}
    deps._container = container

    app.include_router(claims_router.router)

    @app.get("/healthz", tags=["meta"])
    def healthz():
        return {"status": "ok"}

    @app.get("/", response_class=HTMLResponse, include_in_schema=False)
    def index(request: Request):
        return TEMPLATES.TemplateResponse(
            request=request,
            name="index.html",
            context={"claims": _recent_claims(container)},
        )

    app.mount(
        "/static",
        StaticFiles(directory="src/claims/ui/static"),
        name="static",
    )
    return app


def _recent_claims(container) -> list[dict]:
    with container["session_factory"]() as s:
        rows = s.execute(select(Claim).order_by(Claim.created_at.desc()).limit(20)).scalars().all()
        return [
            {
                "id": r.id,
                "claim_number": r.claim_number,
                "claimant": r.claimant_name,
                "status": r.status,
                "risk": r.risk_score,
            }
            for r in rows
        ]


app = create_app()
