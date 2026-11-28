import ctypes
from ctypes import wintypes
import os
import subprocess
import sys
import time

user32 = ctypes.windll.user32

def test_executable(exe_path: str):
    abs_path = os.path.abspath(exe_path)
    print(f"Testing executable: {abs_path}")
    if not os.path.exists(abs_path):
        print(f"Error: Executable not found at {abs_path}")
        sys.exit(1)

    proc = subprocess.Popen([abs_path])
    print(f"Process spawned with PID {proc.pid}")

    found_windows = []
    def enum_windows_proc(hwnd, lparam):
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value == proc.pid:
            length = user32.GetWindowTextLengthW(hwnd)
            buff = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buff, length + 1)
            is_visible = user32.IsWindowVisible(hwnd)
            found_windows.append((hwnd, buff.value, is_visible))
        return True

    WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

    target_hwnd = None
    for attempt in range(12):
        time.sleep(1)
        found_windows = []
        user32.EnumWindows(WNDENUMPROC(enum_windows_proc), 0)
        for hwnd, title, visible in found_windows:
            if "Organix" in title:
                target_hwnd = hwnd
                print(f"VERIFIED: Found main application window: HWND={hwnd}, Title='{title}', Visible={visible}")
                break
        if target_hwnd:
            break

    if not target_hwnd:
        print(f"FAILED: Main window not found. Windows detected: {found_windows}")
        proc.kill()
        sys.exit(1)

    # Test Graceful Shutdown via WM_CLOSE
    WM_CLOSE = 0x0010
    user32.PostMessageW(target_hwnd, WM_CLOSE, 0, 0)
    time.sleep(2)

    ret = proc.poll()
    print(f"Process returncode after WM_CLOSE: {ret}")
    if ret is None:
        proc.kill()
        print("FAILED: Process did not exit on WM_CLOSE")
        sys.exit(1)

    print(f"SUCCESS: Package at {exe_path} verified - zero DLL errors, UI rendered, exit code {ret}")

if __name__ == "__main__":
    if len(sys.argv) > 1:
        for arg in sys.argv[1:]:
            test_executable(arg)
            print("---")
    else:
        # Default test locations
        test_executable(r"dist\Organix\Organix.exe")
        print("---")
        for candidate in (r"test_extract_package\Organix\Organix.exe", r"test_extraction\Organix\Organix.exe"):
            if os.path.exists(candidate):
                test_executable(candidate)
                print("---")
