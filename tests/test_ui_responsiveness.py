"""
Automated tests for UI threading, background worker responsiveness, and chunked rendering.
"""

import queue
import threading
import time
import tkinter as tk
from tkinter import ttk
import unittest

from organix.ui.app import OrganixApp
from organix.ui.worker import AsyncWorker, chunked_tree_insert


class TestUIResponsiveness(unittest.TestCase):
    """Test background execution, queue dispatch, cancellation, and chunked insertion."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()

    def tearDown(self):
        try:
            if self.root.winfo_exists():
                self.root.destroy()
        except Exception:
            pass

    def test_worker_runs_outside_main_thread(self):
        """Verify worker target executes on a background thread, not the GUI thread."""
        main_tid = threading.get_ident()
        worker_tid = None
        completed_event = threading.Event()

        def _task(cancel_event, queue):
            nonlocal worker_tid
            worker_tid = threading.get_ident()
            time.sleep(0.05)
            return "ok"

        worker = AsyncWorker(self.root)
        worker.start(
            target=_task,
            on_complete=lambda res: completed_event.set()
        )

        # Pump Tkinter event loop until complete
        start = time.perf_counter()
        while not completed_event.is_set() and (time.perf_counter() - start < 2.0):
            self.root.update()
            time.sleep(0.01)

        self.assertTrue(completed_event.is_set())
        self.assertIsNotNone(worker_tid)
        self.assertNotEqual(main_tid, worker_tid, "Worker must NOT run on Tkinter main thread!")

    def test_worker_cooperative_cancellation(self):
        """Verify worker can be cooperatively cancelled without hanging or freezing."""
        cancelled_called = threading.Event()

        def _long_task(cancel_event, queue):
            for _ in range(50):
                if cancel_event.is_set():
                    return
                time.sleep(0.05)

        worker = AsyncWorker(self.root)
        worker.start(
            target=_long_task,
            on_cancelled=lambda: cancelled_called.set()
        )

        time.sleep(0.05)
        worker.cancel()

        start = time.perf_counter()
        while not cancelled_called.is_set() and (time.perf_counter() - start < 2.0):
            self.root.update()
            time.sleep(0.01)

        self.assertTrue(cancelled_called.is_set(), "Worker cancellation must trigger on_cancelled")
        self.assertFalse(worker.is_running)

    def test_worker_exception_handling(self):
        """Verify exceptions in background threads are safely caught and routed to on_error."""
        error_msg = None
        error_received = threading.Event()

        def _failing_task(cancel_event, queue):
            raise RuntimeError("Disk simulation failure")

        def _on_err(err):
            nonlocal error_msg
            error_msg = err
            error_received.set()

        worker = AsyncWorker(self.root)
        worker.start(target=_failing_task, on_error=_on_err)

        start = time.perf_counter()
        while not error_received.is_set() and (time.perf_counter() - start < 2.0):
            self.root.update()
            time.sleep(0.01)

        self.assertTrue(error_received.is_set())
        self.assertIn("Disk simulation failure", error_msg)

    def test_chunked_tree_insert(self):
        """Verify chunked_tree_insert populates Treeview smoothly without blocking."""
        tree = ttk.Treeview(self.root, columns=("col1", "col2"))
        tree.pack()

        test_data = [(f"item_{i}", f"val_{i}") for i in range(120)]
        finished = threading.Event()

        chunked_tree_insert(
            tree,
            test_data,
            chunk_size=30,
            interval_ms=5,
            on_finish=lambda total: finished.set()
        )

        start = time.perf_counter()
        while not finished.is_set() and (time.perf_counter() - start < 2.0):
            self.root.update()
            time.sleep(0.01)

        self.assertTrue(finished.is_set())
        children = tree.get_children()
        self.assertEqual(len(children), 120)

    def test_organix_app_shell_nine_workspaces(self):
        """Verify OrganixApp instantiates all workspaces (including Document Compare) with left sidebar navigation."""
        app = OrganixApp(self.root)
        self.assertEqual(len(app.workspaces), 10)
        self.assertEqual(len(app.nav_buttons), 10)

        # Switch across all workspaces
        for i in range(len(app.workspaces)):
            app.switch_workspace(i)
            self.root.update()
            self.assertEqual(app.current_workspace_index, i)

        # Test graceful shutdown
        app._on_close()


if __name__ == "__main__":
    unittest.main()
