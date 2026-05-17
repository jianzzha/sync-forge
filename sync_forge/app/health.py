import subprocess
import threading

import structlog
from fastapi import FastAPI
from fastapi.responses import JSONResponse

log = structlog.get_logger()

app = FastAPI(docs_url=None, redoc_url=None)

_github_client = None
_gitlab_client = None


def set_clients(github, gitlab):
    global _github_client, _gitlab_client
    _github_client = github
    _gitlab_client = gitlab


@app.get("/health/live")
def liveness():
    return {"status": "ok"}


@app.get("/health/ready")
def readiness():
    checks = {}

    if _github_client:
        try:
            checks["github"] = "ok" if _github_client.check_connectivity() else "error"
        except Exception as e:
            checks["github"] = f"error: {e}"
    else:
        checks["github"] = "not configured"

    if _gitlab_client:
        try:
            checks["gitlab"] = "ok" if _gitlab_client.check_connectivity() else "error"
        except Exception as e:
            checks["gitlab"] = f"error: {e}"
    else:
        checks["gitlab"] = "not configured"

    try:
        result = subprocess.run(
            ["claude", "--version"], capture_output=True, timeout=5,
        )
        checks["claude"] = "ok" if result.returncode == 0 else "error"
    except Exception:
        checks["claude"] = "error: not found"

    all_ok = all(v == "ok" for v in checks.values())
    status_code = 200 if all_ok else 503
    return JSONResponse(content={"checks": checks}, status_code=status_code)


def start_health_server(port: int = 8080):
    import uvicorn

    def _run():
        uvicorn.run(app, host="0.0.0.0", port=port, log_level="warning")

    t = threading.Thread(target=_run, daemon=True)
    t.start()
    log.info("health_server_started", port=port)
