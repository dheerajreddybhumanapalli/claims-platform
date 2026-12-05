"""Application container: builds every adapter once and shares it via ``get_container``.

Tests bypass this by passing explicit dependencies to ``create_app``.
"""

from claims.config import get_settings

_container = None


def _build_container() -> dict:
    from claims.assessment import build_adjudicator, build_assessor
    from claims.db import init_db, make_engine, make_session_factory
    from claims.pipeline.stepfunctions import build_workflow
    from claims.queue import build_queue
    from claims.storage import build_blob_store

    s = get_settings()
    engine = make_engine(s.database_url)
    init_db(engine)
    factory = make_session_factory(engine)
    store = build_blob_store(s)
    queue = build_queue(s)
    assessor = build_assessor(s)
    adjudicator = build_adjudicator(s)
    workflow = build_workflow(
        s,
        session_factory=factory,
        store=store,
        assessor=assessor,
        adjudicator=adjudicator,
        queue=queue,
    )
    return {
        "settings": s,
        "engine": engine,
        "session_factory": factory,
        "store": store,
        "queue": queue,
        "workflow": workflow,
    }


def get_container() -> dict:
    """Process-wide container singleton."""
    global _container
    if _container is None:
        _container = _build_container()
    return _container
