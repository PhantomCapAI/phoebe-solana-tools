"""
workers/worker.py
Background Worker

Fixes vs v1:
  - Calls init_connections() at startup — fails fast with clear error
  - process_job is awaited (not fire-and-forget) to catch exceptions
  - Structured JSON logging
  - Graceful SIGTERM handler
  - --agent validation on startup

Usage:
  python -m workers.worker                   # all queues
  python -m workers.worker --agent outreach  # single queue
"""

import sys
import os
import json
import signal
import asyncio
import logging
import argparse

# Project root on path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Config validated first — exits if DATABASE_URL / ANTHROPIC_API_KEY missing
from core import config  # noqa: F401 — side-effect: validates env vars
config.warn_missing()

from core.orchestrator import (
    get_redis, get_db, AGENT_REGISTRY,
    complete_job, fail_job, init_connections,
)

logging.basicConfig(
    level=logging.INFO,
    format='{"time":"%(asctime)s","level":"%(levelname)s","logger":"%(name)s","msg":"%(message)s"}',
    datefmt="%Y-%m-%dT%H:%M:%S",
)
log = logging.getLogger("worker")

_shutdown = False


def _on_sigterm(*_):
    global _shutdown
    log.info("SIGTERM received — shutting down gracefully")
    _shutdown = True


signal.signal(signal.SIGTERM, _on_sigterm)
signal.signal(signal.SIGINT,  _on_sigterm)


def _load_agent(name: str):
    """Lazy-load agent run() function by name."""
    if name == "lead_gen":
        from agents.lead_gen.agent import run
        return run
    if name == "content":
        from agents.content.agent import run
        return run
    if name == "outreach":
        from agents.outreach.agent import run
        return run
    if name in ("analytics", "optimizer"):
        from agents.analytics.agent import run
        return run
    raise ValueError(f"Unknown agent: {name!r}")


async def process_job(agent: str, raw_job: str):
    try:
        job    = json.loads(raw_job)
        job_id = job.get("job_id")
    except (json.JSONDecodeError, KeyError) as e:
        log.error("Malformed job payload: %s — %s", raw_job[:100], e)
        return

    db = await get_db()
    await db.execute(
        "UPDATE agent_jobs SET status='running', started_at=NOW() WHERE id=$1",
        job_id
    )
    log.info("Running job %d [%s:%s]", job_id, agent, job.get("job_type"))

    try:
        run_fn = _load_agent(agent)
        result = await run_fn(job)
        await complete_job(job_id, result)
        log.info("Job %d done: %s", job_id, result)
    except Exception as e:
        log.exception("Job %d raised exception: %s", job_id, e)
        await fail_job(job_id, str(e), retryable=True)


async def run_worker(agents: list[str]):
    global _shutdown

    log.info("Initializing connections...")
    await init_connections()

    r      = await get_redis()
    queues = [AGENT_REGISTRY[a] for a in agents if a in AGENT_REGISTRY]
    log.info("Worker ready — listening on: %s", queues)

    # Process jobs sequentially per worker instance.
    # Run multiple worker processes for parallelism.
    while not _shutdown:
        try:
            item = await r.blpop(queues, timeout=5)
            if item is None:
                continue

            queue_name, raw_job = item
            agent_name = next(
                (a for a, q in AGENT_REGISTRY.items() if q == queue_name), "unknown"
            )
            # Await directly so exceptions are caught and logged above
            await process_job(agent_name, raw_job)

        except Exception as e:
            if not _shutdown:
                log.error("Worker loop error: %s", e)
                await asyncio.sleep(2)

    log.info("Worker shutdown complete")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Phantom Economy Background Worker")
    parser.add_argument(
        "--agent", type=str, default=None,
        choices=list(AGENT_REGISTRY.keys()),
        help="Run a single agent queue. Omit to run all."
    )
    args = parser.parse_args()

    agents = [args.agent] if args.agent else list(AGENT_REGISTRY.keys())
    asyncio.run(run_worker(agents))
