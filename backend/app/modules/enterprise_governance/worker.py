"""Durable worker for configured governance quality jobs.

Run separately from FastAPI: ``python -m app.modules.enterprise_governance.worker``.
Claims use PostgreSQL row locks with SKIP LOCKED to avoid duplicate execution.
"""

from __future__ import annotations

import logging
import os
import socket
import threading
import time
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.db.session import get_session_factory
from app.modules.enterprise_governance.models import (
    GovernanceJobDefinition,
    GovernanceJobRun,
    GovernanceWorkerHeartbeat,
)
from app.modules.enterprise_governance.quality_service import run_dataset_quality

logger = logging.getLogger("chieta.governance.worker")
POLL_SECONDS = 3
HEARTBEAT_SECONDS = 15
STALE_AFTER_SECONDS = 900


def _worker_id() -> str:
    return f"{socket.gethostname()}-{os.getpid()}"


def _heartbeat(session_factory, worker_id: str) -> None:
    now = datetime.now(UTC)
    with session_factory() as db:
        row = db.get(GovernanceWorkerHeartbeat, worker_id)
        if row is None:
            db.add(GovernanceWorkerHeartbeat(worker_id=worker_id, last_seen_at=now))
        else:
            row.last_seen_at = now
        db.commit()


def _claim(session_factory) -> GovernanceJobRun | None:
    now = datetime.now(UTC)
    with session_factory() as db:
        stale = db.scalar(
            select(GovernanceJobRun)
            .where(
                GovernanceJobRun.status == "running",
                GovernanceJobRun.started_at < now - timedelta(seconds=STALE_AFTER_SECONDS),
            )
            .order_by(GovernanceJobRun.started_at)
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        if stale is not None:
            job = db.get(GovernanceJobDefinition, stale.job_id)
            stale.status = "failed"
            stale.message = "Worker heartbeat was lost during execution."
            stale.completed_at = now
            if job and stale.attempt < job.max_attempts:
                db.add(
                    GovernanceJobRun(
                        job_id=job.id,
                        dataset_id=stale.dataset_id,
                        status="pending",
                        message="Retry queued after stale worker recovery.",
                        attempt=stale.attempt + 1,
                        requested_by=stale.requested_by,
                        is_synthetic=stale.is_synthetic,
                    )
                )
            db.commit()
            return None
        run = db.scalar(
            select(GovernanceJobRun)
            .where(GovernanceJobRun.status == "pending")
            .order_by(GovernanceJobRun.created_at)
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        if run is None:
            job = db.scalar(
                select(GovernanceJobDefinition)
                .where(
                    GovernanceJobDefinition.enabled.is_(True),
                    GovernanceJobDefinition.interval_seconds.is_not(None),
                    GovernanceJobDefinition.next_run_at <= now,
                )
                .order_by(GovernanceJobDefinition.next_run_at)
                .with_for_update(skip_locked=True)
                .limit(1)
            )
            if job is not None:
                job.next_run_at = now + timedelta(seconds=job.interval_seconds or 60)
                run = GovernanceJobRun(
                    job_id=job.id,
                    dataset_id=job.dataset_id,
                    status="pending",
                    attempt=1,
                    requested_by=None,
                    is_synthetic=job.is_synthetic,
                )
                db.add(run)
                db.flush()
        if run is None:
            db.commit()
            return None
        run.status = "running"
        run.started_at = now
        db.commit()
        db.expunge(run)
        return run


def _execute(session_factory, run_id) -> None:
    with session_factory() as db:
        run = db.get(GovernanceJobRun, run_id)
        if run is None:
            return
        job = db.get(GovernanceJobDefinition, run.job_id)
        if job is None:
            run.status = "failed"
            run.message = "Job definition no longer exists."
            run.completed_at = datetime.now(UTC)
            db.commit()
            return
        try:
            if job.handler_key != "quality_validation" or run.dataset_id is None:
                raise ValueError("No supported handler is configured for this job.")
            quality_run = run_dataset_quality(db, run.dataset_id, run.requested_by)
            run.status = "completed"
            run.message = "Quality validation completed from stored catalogue profiles."
            run.result = {
                "quality_run_id": str(quality_run.id),
                "rules_evaluated": quality_run.rules_evaluated,
                "issues_found": quality_run.issues_found,
                "synthetic": run.is_synthetic,
            }
        except Exception:
            db.rollback()
            run = db.get(GovernanceJobRun, run_id)
            if run is None:
                return
            job = db.get(GovernanceJobDefinition, run.job_id)
            run.status = "failed"
            run.message = (
                "Execution failed. The source data was not changed. Review server logs for details."
            )
            if job and run.attempt < job.max_attempts:
                retry = GovernanceJobRun(
                    job_id=job.id,
                    dataset_id=run.dataset_id,
                    status="pending",
                    message="Automatic retry queued after a failed attempt.",
                    attempt=run.attempt + 1,
                    requested_by=run.requested_by,
                    is_synthetic=run.is_synthetic,
                )
                db.add(retry)
        run.completed_at = datetime.now(UTC)
        db.commit()


def run_once(session_factory=None) -> bool:
    factory = session_factory or get_session_factory()
    run = _claim(factory)
    if run is None:
        return False
    _execute(factory, run.id)
    return True


def run_worker() -> None:
    session_factory = get_session_factory()
    worker_id = _worker_id()
    stop = threading.Event()
    heartbeat_thread = threading.Thread(
        target=_heartbeat_loop,
        args=(session_factory, worker_id, stop),
        name="governance-worker-heartbeat",
        daemon=True,
    )
    logger.info("governance_worker_started", extra={"worker_id": worker_id})
    heartbeat_thread.start()
    try:
        while True:
            if not run_once(session_factory):
                time.sleep(POLL_SECONDS)
    finally:
        stop.set()
        heartbeat_thread.join(timeout=HEARTBEAT_SECONDS)


def _heartbeat_loop(session_factory, worker_id: str, stop: threading.Event) -> None:
    while not stop.is_set():
        try:
            _heartbeat(session_factory, worker_id)
        except Exception:
            logger.warning("governance_worker_heartbeat_failed")
        if stop.wait(HEARTBEAT_SECONDS):
            break


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run_worker()
