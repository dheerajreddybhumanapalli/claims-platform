"""In-process workflow runner. The local stand-in for Step Functions.

Same step order and same side effects as the AWS state machine, so swapping
``LocalWorkflow`` for ``StepFunctionsWorkflow`` changes no call sites.
"""

import threading

from ..models import Claim, ProcessingJob
from .steps import step_adjudicate, step_assess


class LocalWorkflow:
    def __init__(
        self, session_factory, store, assessor, adjudicator, queue, review_confidence=0.75
    ):
        self.session_factory = session_factory
        self.store = store
        self.assessor = assessor
        self.adjudicator = adjudicator
        self.queue = queue
        self.review_confidence = review_confidence
        self._stop = threading.Event()
        self._worker: threading.Thread | None = None

    # --- Workflow protocol -------------------------------------------------
    def start(self, claim_id: str) -> str:
        self.queue.publish(claim_id)
        self._ensure_worker()
        return f"local-{claim_id}"

    # --- execution ---------------------------------------------------------
    def run_claim(self, claim_id: str) -> None:
        """Process one claim end to end, recording job state and claim status."""
        with self.session_factory() as session:
            claim = session.get(Claim, claim_id)
            if claim is None:
                return
            job = _claim_job(session, claim_id, "running")
            session.commit()
            try:
                claim.status = "processing"
                session.commit()

                assessment = step_assess(session, claim, self.store, self.assessor)
                session.refresh(claim)
                step_adjudicate(
                    session,
                    claim,
                    assessment,
                    self.adjudicator,
                    review_confidence=self.review_confidence,
                )

                job.state = "succeeded"
                job.error = ""
                session.commit()
            except Exception as exc:  # noqa: BLE001 - pipeline boundary
                session.rollback()
                claim = session.get(Claim, claim_id)
                if claim is not None:
                    claim.status = "failed"
                job = _claim_job(session, claim_id, "failed")
                job.error = f"{type(exc).__name__}: {exc}"
                session.commit()

    # --- worker lifecycle --------------------------------------------------
    def _ensure_worker(self) -> None:
        if self._worker and self._worker.is_alive():
            return
        self._stop.clear()
        self._worker = threading.Thread(target=self._loop, daemon=True)
        self._worker.start()

    def _loop(self) -> None:
        while not self._stop.is_set():
            claim_id = self.queue.consume()
            if claim_id is None:
                self._stop.wait(0.05)
                continue
            self.run_claim(claim_id)

    def stop(self) -> None:
        self._stop.set()


def _claim_job(session, claim_id: str, state: str) -> ProcessingJob:
    job = (
        session.query(ProcessingJob)
        .filter(ProcessingJob.claim_id == claim_id)
        .order_by(ProcessingJob.created_at.desc())
        .first()
    )
    if job is None:
        job = ProcessingJob(claim_id=claim_id, state=state)
        session.add(job)
    else:
        job.state = state
    return job
