"""HTTP routes for the data center. Token values never leave the server."""
from __future__ import annotations

from fastapi import Request
from fastapi.responses import JSONResponse, RedirectResponse

from workbench.datacenter.oauth import OAuthError, begin_auth, finish_auth, safe_error
from workbench.datacenter.runtime import set_auto
from workbench.datacenter.status import datacenter_status
from workbench.datacenter.sync import run_manual
from workbench.guard import write_decision
from workbench.store import WorkbenchError


def register(app):
    @app.get("/api/datacenter/status")
    def api_status():
        return datacenter_status()

    @app.post("/api/datacenter/oauth/start")
    def api_oauth_start(request: Request):
        allowed, message = write_decision(request)
        if not allowed:
            return JSONResponse({"ok": False, "error": message}, status_code=403)
        try:
            url = begin_auth()
        except OAuthError as exc:
            return JSONResponse({"ok": False, "error": str(exc)}, status_code=400)
        return {"ok": True, "url": url}

    @app.get("/api/datacenter/oauth/callback")
    def api_oauth_callback(code: str = "", state: str = "", error: str = ""):
        if error:
            return RedirectResponse("/#datacenter", status_code=302)
        try:
            finish_auth(code, state)
        except OAuthError:
            return RedirectResponse("/#datacenter", status_code=302)
        return RedirectResponse("/#datacenter", status_code=302)

    @app.post("/api/datacenter/sync")
    def api_sync(request: Request):
        allowed, message = write_decision(request)
        if not allowed:
            return JSONResponse({"ok": False, "error": message}, status_code=403)
        try:
            return run_manual()
        except Exception as exc:
            raise WorkbenchError(safe_error(exc)) from exc

    @app.post("/api/datacenter/auto")
    async def api_auto(request: Request):
        allowed, message = write_decision(request)
        if not allowed:
            return JSONResponse({"ok": False, "error": message}, status_code=403)
        body = await request.json()
        enabled = set_auto(bool(body.get("enabled")))
        return {"ok": True, "auto_sync": enabled}
