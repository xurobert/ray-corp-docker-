FROM node:22-alpine

# 安装必要依赖
RUN apk add --no-cache \
    python3 \
    py3-pip \
    git \
    curl \
    bash \
    davfs2

# 安装 OpenClaw
RUN npm install -g openclaw

# 安装开发工具
RUN npm install -g @anthropic-ai/claude-code typescript ts-node

# 创建工作目录
WORKDIR /app

# 创建共享目录挂载点
RUN mkdir -p /shared/tasks /shared/handoff /shared/assets /shared/files

# 创建多个 Agent 目录
RUN mkdir -p /root/.openclaw-agents/{game-studio,test-engineering,ai-rd,qa-ci}

# 复制启动脚本
COPY start.sh /app/start.sh
RUN chmod +x /app/start.sh

# 暴露端口（每个 Agent 一个端口范围）
EXPOSE 18791-18795 8081-8085

# 启动
CMD ["/app/start.sh"]
