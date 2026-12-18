from concurrent.futures import ThreadPoolExecutor

from celery import Celery

from .agents import perform
from .config import cfg
from .indexer import refresh

queue = Celery("devpilot", broker=cfg.redis_url or "memory://")
queue.conf.update(
    task_ignore_result=True,
    accept_content=["json"],
    task_serializer="json",
    worker_prefetch_multiplier=1,
    broker_connection_retry_on_startup=True,
    broker_connection_timeout=6,
    broker_transport_options={"max_retries": 1},
    task_soft_time_limit=1500,
    task_time_limit=1560,
)
executor = ThreadPoolExecutor(max_workers=2)


@queue.task(name="pilot.process")
def process(action, key):
    (refresh if action == "index" else perform)(key)


def submit(action, key):
    if cfg.task_mode == "celery":
        process.apply_async(args=(action, key), retry=False)
    else:
        executor.submit(process.run, action, key)
