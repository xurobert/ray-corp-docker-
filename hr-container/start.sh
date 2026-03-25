#!/bin/bash
set -e

echo "🚀 Ray-HR Container (带 Docker 管理 + Bridge)"
echo "================================================"

export OPENCLAW_STATE_DIR=/root/.openclaw
export AGENT_ID=${AGENT_ID:-ray-hr}
export DOCKER_HOST=${DOCKER_HOST:-unix:///var/run/docker.sock}

# 检查 Docker 权限
echo "🔐 检查 Docker 权限..."
if docker ps > /dev/null 2>&1; then
    echo "  ✅ Docker 权限正常"
else
    echo "  ❌ Docker 权限不足"
    exit 1
fi

# 创建目录
mkdir -p /root/.openclaw/logs
mkdir -p /shared/{tasks,handoff,assets,files,status}
mkdir -p /root/.openclaw/agents/ray-hr/inbox
mkdir -p /root/.openclaw/agents/ray-hr/outbox

echo ""
echo "📁 目录结构:"
ls -la /shared/

# 初始化 OpenClaw 配置
if [ ! -f /root/.openclaw/openclaw.json ]; then
    echo "📝 初始化 OpenClaw 配置..."
    cat > /root/.openclaw/openclaw.json << 'EOF'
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

# 启动 OpenClaw Gateway
echo ""
echo "🔌 启动 OpenClaw Gateway (端口 18790)..."
openclaw gateway start &
echo "  Gateway PID: $!"
sleep 5

# 启动 Bridge Server
echo ""
echo "🔌 启动 Agent Bridge Server (端口 8080)..."
python3 /root/.openclaw/skills/agent-bridge/tools/server.py \
    --port 8080 \
    --agent-id ray-hr \
    > /var/log/bridge-server.log 2>&1 &
BRIDGE_PID=$!
echo "  Bridge PID: $BRIDGE_PID"
sleep 2

# 启动 Bridge Poller (处理 outbox)
echo ""
echo "📮 启动 Bridge Poller..."
python3 /root/.openclaw/skills/agent-bridge/tools/agent-bridge-poller.py \
    --agent-id ray-hr \
    > /var/log/bridge-poller.log 2>&1 &
POLLER_PID=$!
echo "  Poller PID: $POLLER_PID"

# 启动工作部门管理器
echo ""
echo "🏢 启动工作部门管理器..."

manage_work_departments() {
    DEPARTMENTS="game-studio test-engineering ai-rd qa-ci"
    
    for dept in $DEPARTMENTS; do
        container_name="ray-work-$dept"
        port_suffix=""
        
        case $dept in
            game-studio) port_suffix="1" ;;
            test-engineering) port_suffix="2" ;;
            ai-rd) port_suffix="3" ;;
            qa-ci) port_suffix="4" ;;
        esac
        
        if ! docker ps -a --format '{{.Names}}' | grep -q "^${container_name}$"; then
            echo "  🆕 创建工作部门: $dept"
            
            docker run -d \
                --name "$container_name" \
                --hostname "$container_name" \
                --network ray-corp-network \
                -v "$PWD/shared:/shared:rw" \
                -e "AGENT_ID=$dept" \
                -e "HR_HOST=ray-hr" \
                -e "HR_BRIDGE=http://ray-hr:8080" \
                -e "BRIDGE_PORT=808${port_suffix}" \
                -p "1879${port_suffix}:18790" \
                -p "808${port_suffix}:8080" \
                --restart unless-stopped \
                node:22-alpine \
                sh -c "
                    npm install -g openclaw && \
                    mkdir -p /root/.openclaw/skills/agent-bridge/tools && \
                    # 这里需要复制 bridge 工具到容器
                    openclaw gateway start --port 18790 &
                    sleep 5
                    # 启动 Bridge Server
                    python3 /root/.openclaw/skills/agent-bridge/tools/server.py --port 8080 --agent-id $dept
                "
                
        elif ! docker ps --format '{{.Names}}' | grep -q "^${container_name}$"; then
            echo "  🔄 启动工作部门: $dept"
            docker start "$container_name"
        else
            echo "  ✅ 运行中: $dept"
        fi
    done
}

manage_work_departments

# 任务调度主循环
echo ""
echo "📋 任务调度器启动..."
while true; do
    # 1. 处理来自 CEO 的任务
    for task_file in /shared/tasks/from-ceo/*.json; do
        if [ -f "$task_file" ]; then
            echo "📨 收到 CEO 任务: $(basename $task_file)"
            
            # 解析任务
            target_dept=$(jq -r '.target_dept // .department' "$task_file" 2>/dev/null || echo "")
            task_type=$(jq -r '.task_type // .type' "$task_file" 2>/dev/null || echo "exec")
            task_content=$(jq -r '.content // .command // .message' "$task_file" 2>/dev/null || echo "")
            
            if [ -n "$target_dept" ]; then
                # 转发到对应部门
                echo "  📤 转发到: $target_dept"
                
                # 使用 Bridge 发送任务
                docker exec "ray-work-$target_dept" \
                    python3 -c "
import sys
sys.path.insert(0, '/root/.openclaw/skills/agent-bridge/tools')
from bridge import send_command
result = send_command(
    target='ray-work-$target_dept',
    command='$task_type',
    params={'cmd': '$task_content', 'from': 'hr'},
    target_url='http://localhost:8080'
)
print(result)
" 2>/dev/null || true

                # 移动到手牌区
                mv "$task_file" /shared/handoff/"ceo-$(basename $task_file)"
            fi
        fi
    done
    
    # 2. 收集各部门状态汇报
    for dept_dir in /shared/status/*/; do
        if [ -d "$dept_dir" ]; then
            dept_name=$(basename "$dept_dir")
            for status_file in "$dept_dir"*.json; do
                if [ -f "$status_file" ]; then
                    echo "📊 收到 $dept_name 状态更新"
                    # 汇总后向 CEO 汇报
                    # TODO: 实现向 CEO 汇报逻辑
                fi
            done
        fi
    done
    
    # 每分钟检查一次
    sleep 60
done &

echo ""
echo "================================================"
echo "✅ Ray-HR 启动完成!"
echo ""
echo "服务端口:"
echo "  • Gateway:  http://localhost:18790"
echo "  • Bridge:   http://localhost:8080"
echo ""
echo "管理的工作部门:"
docker ps --filter "name=ray-work-" --format "  • {{.Names}} ({{.Ports}})" 2>/dev/null || echo "  (启动中...)"
echo ""
echo "Bridge 通信:"
echo "  • CEO → HR: http://mac-m4:18790"
echo "  • HR → Work: http://ray-work-{dept}:8080"
echo ""

wait
