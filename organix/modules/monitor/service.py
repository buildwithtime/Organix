"""
Folder Monitor Service: Controlled, non-destructive background directory watcher.
"""

from __future__ import annotations

import os
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

from organix.core.file_ops import safe_move_file
from organix.core.history_db import HistoryDatabase
from organix.modules.monitor.profiles import AutomationProfile, AutomationRule


@dataclass
class MonitorEvent:
    timestamp: str
    event_type: str  # "DETECTED", "ORGANIZED", "SKIPPED", "ERROR"
    filename: str
    details: str


class FolderMonitorService:
    """
    Monitors a designated directory in the background and applies authorized rules safely.
    """

    def __init__(self, db: Optional[HistoryDatabase] = None):
        self.db = db or HistoryDatabase()
        self.active_profile: Optional[AutomationProfile] = None
        self._stop_event = threading.Event()
        self._pause_event = threading.Event()
        self._worker_thread: Optional[threading.Thread] = None
        self._lock = threading.RLock()

        self.event_log: list[MonitorEvent] = []
        self.event_callbacks: list[Callable[[MonitorEvent], None]] = []

    def is_running(self) -> bool:
        with self._lock:
            return self._worker_thread is not None and self._worker_thread.is_alive() and not self._stop_event.is_set()

    def is_paused(self) -> bool:
        return self._pause_event.is_set()

    def add_event_callback(self, cb: Callable[[MonitorEvent], None]) -> None:
        self.event_callbacks.append(cb)

    def _emit_event(self, event_type: str, filename: str, details: str):
        now_str = time.strftime("%Y-%m-%d %H:%M:%S")
        evt = MonitorEvent(timestamp=now_str, event_type=event_type, filename=filename, details=details)
        self.event_log.append(evt)
        if len(self.event_log) > 500:
            self.event_log.pop(0)

        for cb in self.event_callbacks:
            try:
                cb(evt)
            except Exception:
                pass

    def start(self, profile: AutomationProfile) -> None:
        with self._lock:
            if self.is_running():
                self.stop()

            self.active_profile = profile
            self._stop_event.clear()
            self._pause_event.clear()

            self._worker_thread = threading.Thread(
                target=self._monitor_loop,
                args=(profile,),
                daemon=True,
                name="OrganixFolderMonitor"
            )
            self._worker_thread.start()
            self._emit_event("SERVICE", str(profile.watch_folder), f"Monitor started for profile '{profile.profile_name}'")

    def pause(self) -> None:
        self._pause_event.set()
        self._emit_event("SERVICE", "—", "Monitoring paused")

    def resume(self) -> None:
        self._pause_event.clear()
        self._emit_event("SERVICE", "—", "Monitoring resumed")

    def stop(self) -> None:
        with self._lock:
            self._stop_event.set()
            if self._worker_thread and self._worker_thread.is_alive():
                self._worker_thread.join(timeout=2.0)
            self._worker_thread = None
            self._emit_event("SERVICE", "—", "Monitoring stopped")

    def _monitor_loop(self, profile: AutomationProfile):
        watch_dir = profile.watch_folder.resolve()
        known_files: set[str] = set()

        # Initial baseline snapshot
        try:
            if watch_dir.is_dir():
                known_files = {f.name for f in watch_dir.iterdir() if f.is_file()}
        except OSError:
            pass

        while not self._stop_event.is_set():
            if self._pause_event.is_set():
                time.sleep(1.0)
                continue

            try:
                if not watch_dir.is_dir():
                    time.sleep(profile.poll_interval_seconds)
                    continue

                current_files = {f.name: f for f in watch_dir.iterdir() if f.is_file() and not f.name.startswith(".")}
                new_file_names = set(current_files.keys()) - known_files

                for fname in new_file_names:
                    file_path = current_files[fname]

                    # Match rules
                    matched_rule: Optional[AutomationRule] = None
                    for rule in profile.rules:
                        if rule.matches(fname):
                            matched_rule = rule
                            break

                    if matched_rule:
                        if profile.auto_execute:
                            # Safely move file into rule's target subfolder
                            dest_dir = watch_dir / matched_rule.destination_subfolder
                            dest_path = dest_dir / fname
                            res = safe_move_file(file_path, dest_path, auto_resolve_collision=True)
                            if res.success:
                                self._emit_event("ORGANIZED", fname, f"Moved to '{matched_rule.destination_subfolder}' via rule '{matched_rule.rule_name}'")
                            else:
                                self._emit_event("ERROR", fname, f"Failed move: {res.error}")
                        else:
                            self._emit_event("DETECTED", fname, f"Matches rule '{matched_rule.rule_name}' -> Target: '{matched_rule.destination_subfolder}' (Manual approval mode)")
                    else:
                        self._emit_event("SKIPPED", fname, "No matching automation rule")

                known_files = set(current_files.keys())

            except Exception as exc:
                self._emit_event("ERROR", str(watch_dir), str(exc))

            # Sleep poll interval in small increments to respond quickly to stop event
            for _ in range(max(1, profile.poll_interval_seconds * 4)):
                if self._stop_event.is_set():
                    break
                time.sleep(0.25)
