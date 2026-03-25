#!/bin/bash
set -e

echo "🚀 Ray-Corp Mac M4 Docker 部署脚本"
echo "===================================="
echo ""

# 检查 Docker
if ! command -v docker &> /dev/null; then
    echo "❌ Docker 未安装"
    echo "请安装 OrbStack: brew install --cask orbstack"
    exit 1
fi

if ! command -v docker-compose > /dev/null 2>&1 && ! docker compose version > /dev/null 2>&1; then
    echo "❌ docker-compose 未安装"
    exit 1
fi

echo "✅ Docker 已安装"
docker --version

# 检查 agent-bridge 工具
if [ ! -d "hr-container/agent-bridge-tools" ]; then
    echo ""
    echo "⚠️  未找到 agent-bridge 工具"
    echo "请确保 ~/.openclaw/skills/agent-bridge/tools/ 存在"
    echo "或者手动复制:"
    echo "  cp -r ~/.openclaw/skills/agent-bridge/tools/* hr-container/agent-bridge-tools/"
    exit 1
fi

# 创建目录结构
echo ""
echo "📁 创建目录结构..."
mkdir -p shared/{tasks,handoff,assets,files,status,from-ceo}
mkdir -p data/hr/{openclaw,agents}
mkdir -p logs/hr

chmod 755 shared data logs

# 检查配置文件
echo ""
echo "📝 检查配置文件..."

if [ ! -f "data/hr/openclaw/openclaw.json" ]; then
    echo "  创建默认配置..."
    cat > data/hr/openclaw/openclaw.json << 'EOF'
{
  "gateway": {
    "port": 18790,
    "mode": "local"
  },
  "agents": {
    "defaults": {
      "model": "openai/kimi-k2.5"
    }
  },
  "plugins": {
    "entries": {
      "feishu": {
        "enabled": true
      }
    }
  }
}
EOF
fi

echo "  ✅ 配置检查完成"

# 构建镜像
echo ""
echo "🔨 构建 HR 镜像（包含 agent-bridge）..."
docker-compose build ray-hr

# 启动服务
echo ""
echo "🚀 启动 HR 和 WebDAV..."
docker-compose up -d ray-hr webdav

# 等待启动
echo ""
echo "⏳ 等待服务启动（约 15 秒）..."
sleep 15

# 检查状态
echo ""
echo "📊 服务状态:"
docker-compose ps

# 检查 HR 的 Docker 权限
echo ""
echo "🔐 检查 HR Docker 权限..."
if docker exec ray-hr docker ps > /dev/null 2>&1; then
    echo "  ✅ HR Docker 权限正常"
else
    echo "  ⚠️  HR Docker 权限可能需要重启容器"
fi

# 检查 Bridge 服务
echo ""
echo "🔌 检查 Bridge 服务..."
if curl -s http://localhost:8080/health > /dev/null 2>&1; then
    echo "  ✅ HR Bridge (8080) 正常运行"
else
    echo "  ⏳ Bridge 启动中，请稍后检查..."
fi

# 查看工作部门（由 HR 自动创建）
echo ""
echo "🏢 工作部门状态:"
sleep 5
docker ps --filter "name=ray-work-" --format "  • {{.Names}}: {{.Status}}" 2>/dev/null || echo "  (正在由 HR 创建中...)"

echo ""
echo "===================================="
echo "✅ 部署完成!"
echo ""
echo "🌐 服务地址:"
echo "  • HR Gateway:  http://localhost:18790"
echo "  • HR Bridge:   http://localhost:8080"
echo "  • WebDAV:      http://localhost:8088"
echo ""
echo "🔗 Bridge 通信地址（给其他 Agent 使用）:"
echo ""
echo "  # 如果是同一台机器:"
echo "  http://localhost:8080"
echo ""
echo "  # 如果是局域网其他机器:"
echo "  http://$(hostname -I | awk '{print $1}'):8080"
echo ""
echo "  # 如果是 Tailscale 网络:"
echo "  http://$(tailscale ip -4 2>/dev/null || echo '100.x.x.x'):8080"
echo ""
echo "📚 管理命令:"
echo "  进入 HR 容器:    docker exec -it ray-hr bash"
echo "  查看日志:        docker-compose logs -f"
echo "  查看 Bridge 日志: docker exec ray-hr tail -f /var/log/bridge-server.log"
echo "  停止所有:        docker-compose down"
echo ""
echo "📖 详细文档: README.md"
echo ""
