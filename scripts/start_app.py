"""Convenience runner to start both FastAPI Backend and Next.js Frontend concurrently."""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path


def main() -> None:
    root_dir = Path(__file__).resolve().parent.parent
    frontend_dir = root_dir / "frontend"

    print("=" * 60)
    print("🚀 Starting Themis VietLegal GraphRAG Application")
    print("=" * 60)
    print("1. Backend API:  http://127.0.0.1:8000/docs")
    print("2. Frontend UI:   http://localhost:3005")
    print("=" * 60)

    # 1. Start FastAPI Backend
    backend_proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.server:app", "--host", "0.0.0.0", "--port", "8000"],
        cwd=root_dir,
    )

    # 2. Start Next.js Frontend
    frontend_proc = subprocess.Popen(
        ["npm.cmd" if sys.platform == "win32" else "npm", "run", "dev"],
        cwd=frontend_dir,
    )

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nShutting down Themis services...")
        backend_proc.terminate()
        frontend_proc.terminate()
        print("Done.")


if __name__ == "__main__":
    main()
