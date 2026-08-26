from fastapi import FastAPI
from workers import asgi

app = FastAPI(title="AI Agent API", version="0.1.0")


@app.get("/")
async def root():
    return {
        "service": "AI Agent API",
        "status": "online",
    }


@app.get("/health")
async def health():
    return {
        "status": "ok",
    }


Default = asgi.entrypoint(app)