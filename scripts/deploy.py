"""Cross-platform Python script to rebuild Docker images and deploy Themis services."""

from __future__ import annotations

import subprocess
import sys
import time


def run_cmd(cmd: list[str], desc: str) -> None:
    print(f"\n>> {desc}...")
    print(f"  Command: {' '.join(cmd)}")
    res = subprocess.run(cmd)
    if res.returncode != 0:
        print(f"[ERROR] {desc} failed with exit code {res.returncode}")
        sys.exit(res.returncode)


def main() -> None:
    print("=" * 64)
    print("[THEMIS VIETLEGAL GRAPHRAG - DOCKER REBUILD & DEPLOY]")
    print("=" * 64)

    # 1. Stop existing containers
    run_cmd(["docker", "compose", "down"], "Stopping running containers")

    # 2. Rebuild images without cache
    run_cmd(["docker", "compose", "build", "--no-cache"], "Rebuilding Docker images")

    # 3. Start services in detached mode
    run_cmd(["docker", "compose", "up", "-d"], "Starting Themis containers")

    # 4. Check status
    time.sleep(3)
    run_cmd(["docker", "compose", "ps"], "Checking service status")

    print("\n" + "=" * 64)
    print("[DEPLOYMENT SUCCESSFUL]")
    print("=" * 64)
    print("Frontend UI (Next.js):     http://localhost:3005")
    print("User Research Workbench:   http://localhost:3005/workbench")
    print("Admin & Graph Ops:          http://localhost:3005/admin")
    print("Backend API Swagger Docs:  http://localhost:8000/docs")
    print("Neo4j Health Check:        http://localhost:8000/api/health")
    print("=" * 64)
    print("To stream live logs: docker compose logs -f\n")


if __name__ == "__main__":
    main()
