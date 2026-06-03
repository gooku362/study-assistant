from __future__ import annotations

import queue
import threading
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Callable, Any


class BackgroundRunner:
    def __init__(self, tk_root, max_workers: int = 4):
        self.root = tk_root
        self.executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="study-bg")
        self.events: queue.Queue[tuple[str, Any]] = queue.Queue()

    def submit(
        self,
        title: str,
        func: Callable,
        on_success: Callable[[Any], None] | None = None,
        on_error: Callable[[Exception], None] | None = None,
        on_finally: Callable[[], None] | None = None,
    ) -> Future:
        future = self.executor.submit(func)

        def done(f: Future) -> None:
            try:
                result = f.result()
                self.root.after(0, lambda: on_success(result) if on_success else None)
            except Exception as exc:
                self.root.after(0, lambda e=exc: on_error(e) if on_error else None)
            finally:
                self.root.after(0, lambda: on_finally() if on_finally else None)

        future.add_done_callback(done)
        return future
