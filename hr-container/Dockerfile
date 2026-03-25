FROM node:22-alpine

# 安装 Docker CLI + Python + Git
RUN apk add --no-cache \
    docker \
    docker-cli \
    docker-compose \
    python3 \
    py3-pip \
    git \
    curl \
    bash \
    jq

# 安装 OpenClaw
RUN npm install -g openclaw

# 创建工作目录
WORKDIR /app

# 创建共享目录
RUN mkdir -p /shared/{tasks,handoff,assets,files,status}
RUN mkdir -p /root/.openclaw /root/.openclaw-agents/ray-hr

# 创建 agent-bridge 目录
RUN mkdir -p /root/.openclaw/skills/agent-bridge/tools

# 复制 agent-bridge 工具
COPY agent-bridge-tools/ /root/.openclaw/skills/agent-bridge/tools/
COPY agent-bridge-config/ /root/.openclaw/skills/agent-bridge/

# 复制启动脚本
COPY start.sh /app/start.sh
RUN chmod +x /app/start.sh

# 暴露端口
# 18790: OpenClaw Gateway
# 8080: Agent Bridge Server
EXPOSE 18790 8080

# 启动
CMD ["/app/start.sh"]
