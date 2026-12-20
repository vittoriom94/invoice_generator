"""Shared bits for the server-rendered pages: templates and flash messages."""

import urllib.parse

import fastapi
from fastapi.responses import RedirectResponse
from starlette.templating import Jinja2Templates

templates = Jinja2Templates(directory="../templates")


def redirect(path: str, message: str, kind: str = "ok", fragment: str = "") -> RedirectResponse:
    params = {"msg": message, "kind": kind}
    if fragment:
        params["at"] = fragment  # lets a long page show the message next to the section it is about
    query = urllib.parse.urlencode(params)
    return RedirectResponse(f"{path}?{query}" + (f"#{fragment}" if fragment else ""), status_code=303)


def flash(request: fastapi.Request) -> dict | None:
    message = request.query_params.get("msg")
    return {"text": message, "kind": request.query_params.get("kind", "ok")} if message else None
