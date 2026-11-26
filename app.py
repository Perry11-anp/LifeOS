from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool

from cloud.gateway import CHUNK_BYTES, dispatch, problem


DIST = Path(__file__).resolve().parent / "frontend" / "dist"
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


@app.api_route("/api/{path:path}", methods=["GET", "HEAD", "POST", "PATCH", "PUT", "DELETE"])
async def api(request: Request, path: str):
    body = bytearray()
    async for part in request.stream():
        if len(body) + len(part) > CHUNK_BYTES:
            return problem(413, "请使用 LifeOS 应用分段上传此文件。")
        body.extend(part)
    return await run_in_threadpool(dispatch, request, f"/api/{path}", bytes(body))


# Vercel promotes these assets to its CDN while keeping API routes on the function.
app.frontend("/", directory=DIST)
