# ==============================================================================
# Themis VietLegal GraphRAG — Docker Rebuild & Deployment Script (PowerShell)
# ==============================================================================

Write-Host "================================================================" -ForegroundColor Cyan
Write-Host "🚀 THEMIS VIETLEGAL GRAPHRAG — DOCKER REBUILD & DEPLOYMENT" -ForegroundColor Cyan
Write-Host "================================================================" -ForegroundColor Cyan

# 1. Stop existing containers
Write-Host "[1/4] Dừng các container đang chạy..." -ForegroundColor Yellow
docker compose down

# 2. Rebuild images with clean build
Write-Host "[2/4] Đang build lại Docker images (Backend & Frontend Next.js)..." -ForegroundColor Yellow
docker compose build --no-cache

if ($LASTEXITCODE -ne 0) {
    Write-Host "❌ Build Docker thất bại. Vui lòng kiểm tra lại lỗi ở trên." -ForegroundColor Red
    exit 1
}

# 3. Start containers in detached mode
Write-Host "[3/4] Khởi động các dịch vụ Themis..." -ForegroundColor Yellow
docker compose up -d

# 4. Wait for health check
Write-Host "[4/4] Kiểm tra trạng thái dịch vụ..." -ForegroundColor Yellow
Start-Sleep -Seconds 5

docker compose ps

Write-Host "`n================================================================" -ForegroundColor Green
Write-Host "✅ TRIỂN KHAI DOCKER THÀNH CÔNG!" -ForegroundColor Green
Write-Host "================================================================" -ForegroundColor Green
Write-Host "🏠 Frontend UI (Next.js):     http://localhost:3005" -ForegroundColor White
Write-Host "🔬 User Research Workbench:   http://localhost:3005/workbench" -ForegroundColor White
Write-Host "⚙️ Admin & Graph Ops:          http://localhost:3005/admin" -ForegroundColor White
Write-Host "📖 Backend API Swagger Docs:  http://localhost:8000/docs" -ForegroundColor White
Write-Host "📊 Neo4j Health Check:        http://localhost:8000/api/health" -ForegroundColor White
Write-Host "================================================================" -ForegroundColor Green
Write-Host "👉 Để xem logs thời gian thực: docker compose logs -f" -ForegroundColor Cyan
