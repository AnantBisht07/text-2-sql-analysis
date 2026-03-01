#!/bin/bash
# Deployment script for switching to Doltgres

echo "=========================================="
echo "Deploying with Doltgres Database"
echo "=========================================="
echo ""

# Step 1: Stop and remove old containers
echo "[Step 1/5] Stopping old containers..."
docker-compose down -v
docker rm -f pgvector-1 doltgres-test 2>/dev/null || true
echo "  ✓ Old containers removed"
echo ""

# Step 2: Remove old volumes (optional - removes all data!)
read -p "Do you want to remove old database volumes? This will DELETE ALL DATA (y/N): " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    docker volume rm text-2-sql_openanalyst-main_pgvector_data 2>/dev/null || true
    docker volume rm text-2-sql_openanalyst-main_doltgres_data 2>/dev/null || true
    echo "  ✓ Old volumes removed"
else
    echo "  → Keeping existing volumes"
fi
echo ""

# Step 3: Pull Doltgres image
echo "[Step 2/5] Pulling Doltgres image..."
docker pull dolthub/doltgres-server:latest
echo "  ✓ Doltgres image ready"
echo ""

# Step 4: Build application images
echo "[Step 3/5] Building application images..."
docker-compose build --no-cache
echo "  ✓ Application images built"
echo ""

# Step 5: Start services
echo "[Step 4/5] Starting services..."
docker-compose up -d
echo "  ✓ Services started"
echo ""

# Step 6: Wait for health checks
echo "[Step 5/5] Waiting for services to be healthy..."
sleep 5

# Check Doltgres health
echo "  Checking Doltgres..."
docker-compose exec -T doltgres pg_isready -U postgres && echo "    ✓ Doltgres is ready" || echo "    ✗ Doltgres not ready"

# Check Redis health
echo "  Checking Redis..."
docker-compose exec -T redis-1 redis-cli ping | grep -q PONG && echo "    ✓ Redis is ready" || echo "    ✗ Redis not ready"

echo ""
echo "=========================================="
echo "Deployment Complete!"
echo "=========================================="
echo ""
echo "Services:"
echo "  - Doltgres:      localhost:5433"
echo "  - Redis:         localhost:6380"
echo "  - AgentOS API:   http://localhost:8000"
echo "  - Text2SQL API:  http://localhost:8001"
echo ""
echo "Next steps:"
echo "  1. Test Doltgres connection:"
echo "     docker-compose exec doltgres psql -U postgres"
echo ""
echo "  2. View logs:"
echo "     docker-compose logs -f agent-os-1"
echo ""
echo "  3. Test GA integration (see POSTMAN_TESTING.md)"
echo ""
