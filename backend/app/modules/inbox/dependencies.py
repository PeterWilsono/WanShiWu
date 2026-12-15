"""收藏后台任务依赖，测试可替换为无网络处理器。"""

import logging
import queue
import threading
from collections.abc import Callable
from typing import Annotated

from fastapi import Depends

from app.modules.inbox.ai_service import process_bookmark

logger = logging.getLogger("wanshiwu.inbox")

_QUEUE: "queue.Queue[tuple[int, int] | None]" = queue.Queue()
_WORKERS: list[threading.Thread] = []
_WORKER_LOCK = threading.Lock()
_WORKER_COUNT = 2


def _worker_loop() -> None:
    while True:
        item = _QUEUE.get()
        try:
            if item is None:
                return
            bookmark_id, user_id = item
            try:
                process_bookmark(bookmark_id, user_id)
            except Exception:
                logger.exception("bookmark worker failed: id=%s user=%s", bookmark_id, user_id)
        finally:
            _QUEUE.task_done()


def _ensure_workers() -> None:
    with _WORKER_LOCK:
        while len(_WORKERS) < _WORKER_COUNT:
            worker = threading.Thread(
                target=_worker_loop,
                daemon=True,
                name=f"wanshiwu-bookmark-{len(_WORKERS) + 1}",
            )
            worker.start()
            _WORKERS.append(worker)


def enqueue_bookmark(bookmark_id: int, user_id: int) -> None:
    """投递到专属守护线程队列：抓取网页再慢也不占用接口线程与请求数据库会话。"""
    _ensure_workers()
    _QUEUE.put((bookmark_id, user_id))


def get_bookmark_processor() -> Callable[[int, int], None]:
    return enqueue_bookmark


BookmarkProcessor = Annotated[Callable[[int, int], None], Depends(get_bookmark_processor)]
