"""VALEN desk -- local server with a "Build data & refresh" button.

Double-click valen_ui/run_valen_desk.bat (or python valen_ui/server.py). It serves the page at
http://127.0.0.1:8765/ (this PC only) and runs the build when the button is pressed:

  1. AQE outputs  ... pull the latest aqe_valen_dashboard.json, aqe_daily_export.json and the
                      trade journals from GitHub (origin/main) into valen_ui/.inputs/ (read-only copy,
                      the working tree is never touched)
  2. Prices       ... refresh data/panel_daily.parquet from FMP with AQE's own panel builder
                      (needs FMP_API_KEY in AQE/.env; only bars newer than the file are pulled)
  3. Build        ... valen_ui/build.py -> dist/data.json + dist/data.js
  4. The page reloads its data.

A step that fails is reported on the page with its reason and the build carries on with what it
has (AQE rule: loud, never blank). Nothing here places orders or writes to GitHub.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
import webbrowser
from datetime import datetime
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DIST = HERE / "dist"
INPUTS = HERE / ".inputs"
ENV = ROOT / ".env"
PORT = int(os.environ.get("VALEN_PORT", "8765"))
SGT = ZoneInfo("Asia/Singapore")
PY = sys.executable

# Files build.py reads that the AQE nightly run publishes to GitHub.
GIT_FILES = [
    "aegis/output/aqe_valen_dashboard.json",
    "aegis/output/aqe_daily_export.json",
    "aegis/data/persistent/aegis_trade_journal_ARCHIVE_master.json",
    # Market Brief inputs
    "aegis/output/aqe_crown_macro.json",
    "aegis/output/aqe_stage_weather.json",
    "aegis/output/macro_scenarios.json",
    "aegis/output/aqe_sector_map.json",
]
GIT_DIRS = ["aegis/data/journal"]

STATE = {"running": False, "started": None, "finished": None, "steps": [], "log": []}
LOCK = threading.Lock()


def now():
    return datetime.now(SGT).strftime("%Y-%m-%d %H:%M:%S SGT")


def log(line):
    line = line.rstrip()
    if not line:
        return
    with LOCK:
        STATE["log"].append(line)
        STATE["log"] = STATE["log"][-400:]


def step(name, status, detail=""):
    with LOCK:
        for s in STATE["steps"]:
            if s["name"] == name:
                s.update(status=status, detail=detail, at=now())
                return
        STATE["steps"].append({"name": name, "status": status, "detail": detail, "at": now()})


# Where the FMP key may live (first hit wins): the repo's .env, or an FMP.env / .env next to the
# repo folder (the PM keeps FMP.env in "Valen Dashboard"). Read into this process's environment so
# AQE's panel builder inherits it; the key is never logged or sent anywhere but FMP.
KEY_FILES = [ENV, ROOT / "FMP.env", ROOT.parent / "FMP.env", ROOT.parent / ".env"]


def _load_key():
    if os.environ.get("FMP_API_KEY"):
        return "environment"
    for f in KEY_FILES:
        try:
            for line in f.read_text(encoding="utf-8-sig").splitlines():
                k, _, v = line.partition("=")
                v = v.strip().strip('"').strip("'")
                if k.strip() == "FMP_API_KEY" and len(v) > 5:
                    os.environ["FMP_API_KEY"] = v
                    return str(f)
        except OSError:
            continue
    return None


def key_set():
    return _load_key() is not None


def run(cmd, timeout, env=None):
    """Run a command, stream its output into the log, return (ok, last_line)."""
    log("$ " + " ".join(cmd))
    p = subprocess.Popen(cmd, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                         env={**os.environ, **(env or {}), "PYTHONIOENCODING": "utf-8",
                              "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"})
    killed = []
    watchdog = threading.Timer(timeout, lambda: (killed.append(1), p.kill()))
    watchdog.start()
    last = ""
    try:
        for line in p.stdout:
            log(line)
            if line.strip():
                last = line.strip()
        p.wait()
    finally:
        watchdog.cancel()
    if killed:
        return False, f"stopped after {max(1, timeout // 60)} min with no finish"
    return p.returncode == 0, last


REPO = os.environ.get("VALEN_REPO", "TongIncomeWheel/AQE")


def _https_get(url, timeout=30):
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": "valen-desk", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def sync_inputs_https():
    """Download the AQE output files straight from GitHub (fast, no git, no sign-in for a public repo)."""
    paths = list(GIT_FILES)
    for d in GIT_DIRS:
        listing = json.loads(_https_get(f"https://api.github.com/repos/{REPO}/contents/{d}?ref=main"))
        paths += [x["path"] for x in listing if x.get("name", "").endswith(".json")]
    from concurrent.futures import ThreadPoolExecutor

    def one(rel):
        try:
            body = _https_get(f"https://raw.githubusercontent.com/{REPO}/main/{rel}", timeout=60)
        except Exception as exc:  # noqa: BLE001
            log(f"not downloaded: {rel} ({exc})")
            return 0
        out = INPUTS / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(body)
        return 1

    with ThreadPoolExecutor(max_workers=8) as pool:
        got = sum(pool.map(one, paths))
    log(f"downloaded {got} of {len(paths)} AQE files from github.com/{REPO} (main)")
    return got


def sync_inputs():
    try:
        got = sync_inputs_https()
    except Exception as exc:  # noqa: BLE001
        log(f"direct download failed ({type(exc).__name__}: {exc}); trying git")
        got = sync_inputs_git()
    if not got:
        return False, "no AQE output files could be downloaded from GitHub"
    try:
        v = json.loads((INPUTS / GIT_FILES[0]).read_text(encoding="utf-8"))
        return True, f"{got} files · AQE session {v.get('date')} (exported {v.get('exported_at')})"
    except Exception:  # noqa: BLE001
        return True, f"{got} files"


def sync_inputs_git():
    ok, last = run(["git", "fetch", "--depth", "1", "origin", "+main:refs/remotes/origin/main"], timeout=240)
    if not ok:
        log("GitHub fetch failed: " + last)
        return 0
    got = 0
    paths = list(GIT_FILES)
    for d in GIT_DIRS:
        r = subprocess.run(["git", "ls-tree", "--name-only", "origin/main", d + "/"], cwd=ROOT,
                           capture_output=True, text=True)
        paths += [p for p in r.stdout.split() if p.endswith(".json")]
    for rel in paths:
        r = subprocess.run(["git", "show", f"origin/main:{rel}"], cwd=ROOT, capture_output=True)
        if r.returncode != 0:
            log(f"not on GitHub main: {rel}")
            continue
        out = INPUTS / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(r.stdout)
        got += 1
    return got


def build_job():
    with LOCK:
        STATE.update(running=True, started=now(), finished=None, steps=[], log=[])
    try:
        step("1 · AQE outputs from GitHub", "running")
        ok, d = sync_inputs()
        step("1 · AQE outputs from GitHub", "ok" if ok else "failed",
             d if ok else d + " · building from the copy already on this PC")

        step("2 · Prices from FMP", "running")
        if not key_set():
            step("2 · Prices from FMP", "skipped",
                 f"No FMP key. Add FMP_API_KEY=... to {ROOT.parent / 'FMP.env'} (or use the key box), then build again. "
                 "Building on the prices already on this PC.")
        else:
            # One cheap call first, so a wrong key fails in seconds instead of 2,000+ refused pulls.
            ok, last = run([PY, "-c", "import json;from src.data.fmp_client import test_api_key as t;"
                                      "r=t();print(r.get('message'));raise SystemExit(0 if r.get('ok') else 3)"],
                           timeout=60)
            if not ok:
                step("2 · Prices from FMP", "failed",
                     f"FMP key check failed: {last} · fix the key in {ENV} · building on the prices already on this PC")
                ok = None
        if key_set() and ok is not None:
            before = panel_as_of()
            ok, last = run([PY, "-m", "src.data.panel_builder"], timeout=45 * 60)
            after = panel_as_of()
            # panel_builder exits 0 even when every pull was refused: judge by the file itself.
            if ok and after and after != before or ok and after and _fresh(after):
                step("2 · Prices from FMP", "ok", f"prices now end {after} (were {before or 'none'})")
            else:
                step("2 · Prices from FMP", "failed",
                     f"prices still end {after or 'nowhere'} ({last}) · see the build log · "
                     "building on the prices already on this PC")

        shown, local = data_as_of(), panel_as_of()
        if shown and local and local < shown:
            # Never swap good data for older prices: keep what the page shows and say why.
            step("3 · Build dashboard data", "skipped",
                 f"kept the current data (prices to {shown}): this PC's price file ends {local}. "
                 "Add the FMP key and build again to refresh everything.")
            return
        step("3 · Build dashboard data", "running")
        env = {"VALEN_INPUT_ROOT": str(INPUTS)} if (INPUTS / GIT_FILES[0]).exists() else {}
        ok, last = run([PY, str(HERE / "build.py")], timeout=20 * 60, env=env)
        step("3 · Build dashboard data", "ok" if ok else "failed", last)
    except Exception as exc:  # noqa: BLE001
        log(f"build crashed: {type(exc).__name__}: {exc}")
        step("build", "failed", f"{type(exc).__name__}: {exc}")
    finally:
        with LOCK:
            STATE.update(running=False, finished=now())


def _fresh(day, max_days=4):
    try:
        return (datetime.now(SGT).date() - datetime.fromisoformat(day).date()).days <= max_days
    except ValueError:
        return False


def data_as_of():
    """Price date of the data the page shows now (dist/data.json meta.panel_as_of)."""
    try:
        return json.loads((DIST / "data.json").read_text(encoding="utf-8"))["meta"]["panel_as_of"]
    except Exception:  # noqa: BLE001
        return None


def panel_as_of():
    try:
        import pyarrow.parquet as pq
        t = pq.read_table(ROOT / "data" / "panel_daily.parquet", columns=["date"])
        return str(max(t.column("date").to_pylist()))[:10]
    except Exception:  # noqa: BLE001
        return None


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(DIST), **k)

    def log_message(self, *a):  # keep the console quiet
        pass

    def _local(self):
        host = (self.headers.get("Host") or "").split(":")[0]
        return host in ("127.0.0.1", "localhost")

    def _json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def end_headers(self):
        if self.path.split("?")[0].endswith((".json", ".js", ".html", "/")):
            self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_GET(self):
        if not self._local():
            return self._json({"error": "local only"}, 403)
        if self.path.startswith("/api/status"):
            with LOCK:
                s = json.loads(json.dumps(STATE))
            s.update(key_set=key_set(), panel_as_of=panel_as_of(), data_as_of=data_as_of(), server=True)
            return self._json(s)
        return super().do_GET()

    def do_POST(self):
        # Same-PC only, and only from the page (custom header blocks cross-site form posts).
        if not self._local() or self.headers.get("X-Valen") != "1":
            return self._json({"error": "forbidden"}, 403)
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n) or b"{}") if n else {}
        if self.path == "/api/build":
            with LOCK:
                busy = STATE["running"]
            if busy:
                return self._json({"ok": False, "error": "a build is already running"}, 409)
            threading.Thread(target=build_job, daemon=True).start()
            return self._json({"ok": True})
        if self.path == "/api/key":
            k = str(body.get("key") or "").strip()
            if not k or any(c.isspace() for c in k) or len(k) > 200:
                return self._json({"ok": False, "error": "that does not look like a key"}, 400)
            lines = []
            if ENV.exists():
                lines = [l for l in ENV.read_text(encoding="utf-8").splitlines()
                         if not l.strip().startswith("FMP_API_KEY=")]
            ENV.write_text("\n".join(lines + [f"FMP_API_KEY={k}"]) + "\n", encoding="utf-8")
            os.environ["FMP_API_KEY"] = k
            return self._json({"ok": True})
        return self._json({"error": "unknown"}, 404)


def main():
    url = f"http://127.0.0.1:{PORT}/"
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError:
        print(f"VALEN desk already running -> opening {url}")
        webbrowser.open(url)
        return
    print(f"VALEN desk: {url}  (this PC only; close this window to stop)")
    if "--no-browser" not in sys.argv:
        webbrowser.open(url)
    srv.serve_forever()


if __name__ == "__main__":
    main()
