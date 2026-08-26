#!/usr/bin/env bash
# ==============================================================================
# Themis VietLegal GraphRAG — Docker Rebuild & Deployment Script (Bash)
# ==============================================================================

set -e

echo "================================================================"
echo "🚀 THEMIS VIETLEGAL GRAPHRAG — DOCKER REBUILD & DEPLOYMENT"
echo "================================================================"

echo "[1/4] Dừng các container đang chạy..."
docker compose down

echo "[2/4] Đang build lại Docker images (Backend & Frontend Next.js)..."
docker compose build --no-cache

echo "[3/4] Khởi động các dịch vụ Themis..."
docker compose up -d

echo "[4/4] Kiểm tra trạng thái dịch vụ..."
sleep 5
docker compose ps

echo ""
echo "================================================================"
echo "✅ TRIỂN KHAI DOCKER THÀNH CÔNG!"
echo "================================================================"
echo "🏠 Frontend UI (Next.js):     http://localhost:3005"
echo "🔬 User Research Workbench:   http://localhost:3005/workbench"
echo "⚙️ Admin & Graph Ops:          http://localhost:3005/admin"
echo "📖 Backend API Swagger Docs:  http://localhost:8000/docs"
echo "📊 Neo4j Health Check:        http://localhost:8000/api/health"
echo "================================================================"
echo "👉 Để xem logs thời gian thực: docker compose logs -f"
