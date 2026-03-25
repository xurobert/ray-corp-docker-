#!/bin/bash
set -e

echo "🚀 Starting Ray-Work Container..."
echo "=================================="

# 设置环境变量
export OPENCLAW_STATE_DIR=/root/.openclaw
export HR_HOST=${HR_HOST:-ray-hr}
export HR_GATEWAY=${HR_GATEWAY:-http://ray-hr:18790}

# 等待 HR 容器就绪
echo "⏳ 等待 HR 容器就绪..."
until curl -s "${HR_GATEWAY}/health" > /dev/null 2>&1; do
    echo "  等待 HR Gateway..."
    sleep 5
done
echo "✅ HR 容器已就绪"

# 挂载 WebDAV（通过 curl 定期同步）
echo "🌐 配置 WebDAV 同步..."
WEBDAV_URL="${WEBDAV_URL:-http://ray-hr:8080}"
echo "WebDAV URL: $WEBDAV_URL"

# 创建本地共享目录
mkdir -p /shared/{tasks,handoff,assets,files}

# 启动 WebDAV 同步循环
echo "🔄 启动 WebDAV 同步..."
while true; do
    # 从 HR 同步任务
    curl -s "$WEBDAV_URL/tasks/" > /dev/null 2>&1 || true
    
    # 上传完成的工作到 handoff
    for completed in /shared/handoff/*.json; do
        if [ -f "$completed" ]; then
            echo "📤 上传完成的工作: $completed"
            # 上传到 HR
            curl -s -X PUT "$WEBDAV_URL/handoff/$(basename $completed)" \
                --data-binary "@$completed" > /dev/null 2>&1 || true
        fi
    done
    
    sleep 30
done &
SYNC_PID=$!
echo "Sync PID: $SYNC_PID"

# 启动各部门 Agent
echo "🎯 启动工作部门 Agents..."

DEPARTMENTS=${DEPARTMENTS:-"game-studio,test-engineering,ai-rd,qa-ci"}
IFS=',' read -ra DEPT_ARRAY <<< "$DEPARTMENTS"

BASE_PORT=18791
for dept in "${DEPT_ARRAY[@]}"; do
    echo "  🏢 启动 $dept (端口 $BASE_PORT)..."
    
    # 创建 Agent 配置
    mkdir -p /root/.openclaw-agents/$dept
    
    # 启动 Gateway
    openclaw gateway start --port $BASE_PORT &
    
    BASE_PORT=$((BASE_PORT + 1))
done

echo ""
echo "=================================="
echo "✅ Ray-Work 启动完成"
echo ""
echo "部门列表:"
for dept in "${DEPT_ARRAY[@]}"; do
    echo "  - $dept"
done
echo ""
echo "HR 连接: $HR_GATEWAY"
echo "WebDAV: $WEBDAV_URL"
echo ""

# 保持容器运行
wait
