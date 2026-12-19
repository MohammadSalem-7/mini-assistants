import os
import sys
from pathlib import Path

core = Path(__file__).resolve().parent / "core"
sys.path.insert(0, str(core))
if len(sys.argv) > 1 and not sys.argv[1].startswith("--") and not os.environ.get("PERSONA"):
    os.environ["PERSONA"] = sys.argv[1]

if "--wait" in sys.argv:
    import time
    pid = int(sys.argv[sys.argv.index("--wait") + 1])
    if sys.platform == "win32":
        import ctypes
        handle = ctypes.windll.kernel32.OpenProcess(0x00100000, False, pid)
        if handle:
            ctypes.windll.kernel32.WaitForSingleObject(handle, 20000)
            ctypes.windll.kernel32.CloseHandle(handle)
    else:
        for _ in range(200):
            try:
                os.kill(pid, 0)
            except OSError:
                break
            time.sleep(0.1)

if "--persona-id" in sys.argv:
    import persona
    Path(sys.argv[sys.argv.index("--persona-id") + 1]).write_text(persona.ID, encoding="utf-8")
    sys.exit(0)

import assistant

if __name__ == "__main__":
    assistant.main()
