"""Open dist/cards.html in headless Edge/Chrome and list cards whose content does not fit.

Usage: python scripts/check_overflow.py   (after render.py)
Overflowing cards are also outlined in red when the page is opened in a browser.
"""
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    shutil.which("chromium") or "", shutil.which("google-chrome") or "",
]


def main() -> int:
    browser = next((c for c in CANDIDATES if c and Path(c).exists()), None)
    if not browser:
        print("No Edge/Chrome found")
        return 2
    page = (ROOT / "dist" / "cards.html").resolve().as_uri()
    # The page logs "OVERFLOW:<ids>:END" to the console; headless Edge on Windows only
    # writes console messages to chrome_debug.log in its profile folder.
    profile = ROOT / ".cache" / "edge"
    log = profile / "chrome_debug.log"
    log.unlink(missing_ok=True)
    subprocess.run([browser, "--headless=new", "--disable-gpu", f"--user-data-dir={profile}", "--enable-logging",
                    "--v=0", "--virtual-time-budget=15000", "--dump-dom", page],
                   capture_output=True, timeout=180)
    m = None
    for _ in range(20):  # the log is flushed shortly after the browser exits
        out = log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""
        m = re.search(r"OVERFLOW:([^:\"]*):END", out)
        if m:
            break
        time.sleep(0.5)
    if not m:
        print("Could not read the overflow check")
        return 2
    bad = [x for x in m.group(1).split(",") if x]
    print(f"{len(bad)} card(s) overflow" + (f": {', '.join(bad)}" if bad else ""))
    cut = re.search(r"ABILITY:([^\"]*?):END", out)
    cut = [x for x in cut.group(1).split("|") if x] if cut else []
    print(f"{len(cut)} ability text(s) cut" + (f": {', '.join(cut)}" if cut else ""))
    return 1 if bad or cut else 0


if __name__ == "__main__":
    sys.exit(main())
