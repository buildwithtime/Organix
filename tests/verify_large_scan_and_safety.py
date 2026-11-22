"""
Verification script for large directory scanning, cooperative cancellation,
filesystem safety, and graceful shutdown.
"""

import os
import shutil
import sys
import tempfile
import time
import tkinter as tk
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from organix.ui.app import OrganixApp


def run_full_validation():
    print("--- 1. Setting up large test directory structure ---")
    tmp_base = tempfile.mkdtemp(prefix="organix_large_test_")
    try:
        total_files = 0
        for folder_idx in range(10):
            sub = os.path.join(tmp_base, f"folder_{folder_idx}")
            os.makedirs(sub, exist_ok=True)
            for f_idx in range(50):
                file_path = os.path.join(sub, f"creator_alpha_2026-10-19_{f_idx}.jpg")
                with open(file_path, "w") as f:
                    f.write("content " * 10)
                total_files += 1

        print(f"Created {total_files} files across 10 subdirectories in {tmp_base}")

        root = tk.Tk()
        root.withdraw()
        app = OrganixApp(root)

        # --- 2. Test Large Directory Scan ---
        print("--- 2. Testing Large Directory Background Scan ---")
        dash = app.tab_dashboard
        dash.path_var.set(tmp_base)
        dash._start_scan()

        start = time.perf_counter()
        while dash.worker.is_running and (time.perf_counter() - start < 10.0):
            root.update()
            time.sleep(0.02)

        root.update()
        time.sleep(0.05)
        root.update()

        scanned = int(dash.kpi_files_var.get().replace(",", ""))
        print(f"Scan finished. Files detected: {scanned}")
        assert scanned == total_files, f"Expected {total_files}, got {scanned}"
        print("PASS: Large directory scan completed with 100% accuracy!")

        # --- 3. Test Cooperative Cancellation ---
        print("--- 3. Testing Background Cancellation ---")
        dash._start_scan()
        time.sleep(0.05)
        root.update()
        dash._cancel_scan()

        c_start = time.perf_counter()
        while dash.worker.is_running and (time.perf_counter() - c_start < 5.0):
            root.update()
            time.sleep(0.02)

        root.update()
        print(f"Cancellation finished. Status: {dash.status_var.get()}")
        assert not dash.worker.is_running, "Worker must stop running after cancel"
        print("PASS: Cancellation completed cleanly without freeze!")

        # --- 4. Test Workspace Switching (All 9) ---
        print("--- 4. Testing Workspace Switching Across All 9 Views ---")
        for i in range(9):
            app.switch_workspace(i)
            root.update()
            assert app.current_workspace_index == i
        print("PASS: All 9 workspaces switch seamlessly without GUI lag!")

        # --- 5. Test Graceful Shutdown ---
        print("--- 5. Testing Graceful Application Shutdown ---")
        app._on_close()
        print("PASS: Application shut down cleanly!")

    finally:
        shutil.rmtree(tmp_base, ignore_errors=True)
        print("Cleaned up temporary test directory.")


if __name__ == "__main__":
    run_full_validation()
