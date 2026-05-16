"""Edge API gateway — smart routing, request context enrichment, checkout path affinity."""

import json
import os
import uuid
from typing import Any, Optional

import httpx
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from app.routing import ROUTES, build_context, resolve

app = FastAPI(title="MixPay Edge Gateway", version="0.1.0")

INTEL_BUFFER: list[dict[str, Any]] = []


@app.get("/health")
def health():
    return {"service": "mixpay-edge-gateway", "routes": len(ROUTES)}


@app.get("/internal/v1/intel/recent")
def recent_intel(limit: int = 50):
    return {"events": INTEL_BUFFER[-limit:]}


@app.api_route("/{full_path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"])
async def gateway(full_path: str, request: Request):
    path = "/" + full_path
    if path == "/health" or path.startswith("/internal/v1/intel"):
        return JSONResponse({"error": "use dedicated route"}, status_code=404)

    target = resolve(path)
    if not target:
        return JSONResponse({"error": "no route", "path": path}, status_code=404)

    ctx = build_context(dict(request.headers), path, request.method)
    INTEL_BUFFER.append({"id": str(uuid.uuid4()), **ctx})
    if len(INTEL_BUFFER) > 500:
        INTEL_BUFFER.pop(0)

    upstream_path = path
    if target.strip_prefix and path.startswith(target.prefix):
        upstream_path = path[len(target.prefix) :] or "/"
        if not upstream_path.startswith("/"):
            upstream_path = "/" + upstream_path

    url = target.upstream.rstrip("/") + upstream_path
    if request.url.query:
        url += "?" + str(request.url.query)

    headers = {k: v for k, v in request.headers.items() if k.lower() not in ("host", "content-length")}
    headers["X-MixPay-Context"] = json.dumps(ctx)
    if not headers.get("x-mixpay-request-id"):
        headers["X-MixPay-Request-Id"] = str(uuid.uuid4())

    body = await request.body()
    async with httpx.AsyncClient() as client:
        r = await client.request(
            request.method,
            url,
            headers=headers,
            content=body if body else None,
            timeout=60.0,
        )

    return Response(content=r.content, status_code=r.status_code, headers=dict(r.headers))
