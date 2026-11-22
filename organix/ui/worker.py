"""
Thread-safe background worker and UI task dispatcher for Tkinter.
Guarantees the Tkinter main thread is NEVER blocked by disk I/O, hashing, or heavy computation.
"""

from __future__ import annotations

import queue
import threading
import time
import tkinter as tk
from tkinter import ttk
from typing import Any, Callable, Generic, Optional, TypeVar

T = TypeVar("T")


class AsyncWorker:
    """
    Manages a single background asynchronous task with cooperative cancellation,
    throttled progress reporting, and thread-safe queue communication with Tkinter.
    """

    def __init__(self, widget: tk.Misc):
        self.widget = widget
        self.queue: queue.Queue = queue.Queue()
        self.cancel_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._poll_id: Optional[str] = None
        self._is_running = False

        # Callbacks
        self._on_progress: Optional[Callable[[Any], None]] = None
        self._on_complete: Optional[Callable[[Any], None]] = None
        self._on_error: Optional[Callable[[str], None]] = None
        self._on_cancelled: Optional[Callable[[], None]] = None

    @property
    def is_running(self) -> bool:
        return self._is_running and self._thread is not None and self._thread.is_alive()

    def start(
        self,
        target: Callable[..., Any],
        args: tuple = (),
        kwargs: Optional[dict[str, Any]] = None,
        on_progress: Optional[Callable[[Any], None]] = None,
        on_complete: Optional[Callable[[Any], None]] = None,
        on_error: Optional[Callable[[str], None]] = None,
        on_cancelled: Optional[Callable[[], None]] = None,
        thread_name: str = "OrganixAsyncWorker",
    ) -> None:
        """Start execution in a daemon background thread."""
        if self.is_running:
            self.cancel()
            if self._thread:
                self._thread.join(timeout=0.5)

        self.cancel_event.clear()
        self._is_running = True
        self._on_progress = on_progress
        self._on_complete = on_complete
        self._on_error = on_error
        self._on_cancelled = on_cancelled

        kwargs = kwargs or {}

        def _worker_wrapper():
            try:
                result = target(cancel_event=self.cancel_event, queue=self.queue, *args, **kwargs)
                if self.cancel_event.is_set():
                    self.queue.put(("__cancelled__", None))
                else:
                    self.queue.put(("__complete__", result))
            except Exception as exc:
                self.queue.put(("__error__", str(exc)))

        self._thread = threading.Thread(target=_worker_wrapper, daemon=True, name=thread_name)
        self._thread.start()
        self._poll_queue()

    def cancel(self) -> None:
        """Signal cooperative cancellation."""
        self.cancel_event.set()

    def _poll_queue(self) -> None:
        """Poll the message queue on the Tkinter main thread."""
        if not self._is_running:
            return

        try:
            while True:
                msg_type, payload = self.queue.get_nowait()
                if msg_type == "__progress__":
                    if self._on_progress:
                        self._on_progress(payload)
                elif msg_type == "__complete__":
                    self._is_running = False
                    if self._on_complete:
                        self._on_complete(payload)
                    return
                elif msg_type == "__cancelled__":
                    self._is_running = False
                    if self._on_cancelled:
                        self._on_cancelled()
                    return
                elif msg_type == "__error__":
                    self._is_running = False
                    if self._on_error:
                        self._on_error(payload)
                    return
                else:
                    # User-defined message
                    if self._on_progress:
                        self._on_progress((msg_type, payload))
        except queue.Empty:
            pass

        if self._is_running:
            self._poll_id = self.widget.after(40, self._poll_queue)

    def stop(self) -> None:
        """Halt worker and cancel pending poll timers."""
        self.cancel()
        self._is_running = False
        if self._poll_id is not None:
            try:
                self.widget.after_cancel(self._poll_id)
            except Exception:
                pass
            self._poll_id = None


def chunked_tree_insert(
    tree: ttk.Treeview,
    items: list[tuple[Any, ...]],
    chunk_size: int = 50,
    interval_ms: int = 15,
    on_finish: Optional[Callable[[int], None]] = None,
    progress_callback: Optional[Callable[[int, int], None]] = None,
) -> None:
    """
    Smoothly inserts items into a Tkinter Treeview in small timed chunks.
    Prevents GUI lockups / 'Not Responding' when loading hundreds or thousands of rows.
    """
    total = len(items)
    idx = 0

    def _insert_step():
        nonlocal idx
        limit = min(idx + chunk_size, total)
        for i in range(idx, limit):
            tree.insert("", "end", values=items[i])
        idx = limit

        if progress_callback:
            progress_callback(idx, total)

        if idx < total:
            tree.after(interval_ms, _insert_step)
        else:
            if on_finish:
                on_finish(total)

    if total > 0:
        _insert_step()
    else:
        if on_finish:
            on_finish(0)
