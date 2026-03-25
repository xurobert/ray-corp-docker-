# 入门指南

快速在 Mac M4 上部署 Agent 集群

## 前置要求

- Mac Mini M4 (16GB+ 内存推荐)
- macOS 14+ (Sonoma)
- Docker Desktop 或 OrbStack

## 安装 Docker

```bash
# 推荐 OrbStack（更轻量）
brew install --cask orbstack

# 或 Docker Desktop
brew install --cask docker
```

## 克隆项目

```bash
cd ~/Documents
mkdir -p ray-corp
cd ray-corp
git clone https://github.com/xurobert/ray-corp-docker.git
cd ray-corp-docker
```

## 准备 agent-bridge 工具

```bash
# 从 CEO Agent 复制（或手动下载）
cp -r ~/.openclaw/skills/agent-bridge/tools/* \
      hr-container/agent-bridge-tools/

# 确认文件
ls hr-container/agent-bridge-tools/
# 应该看到: bridge.py, server.py, agent-bridge-poller.py
```

## 一键部署

```bash
./deploy.sh
```

部署脚本会：
1. 检查 Docker 环境
2. 创建目录结构
3. 构建 HR 镜像
4. 启动 HR + WebDAV
5. HR 自动创建 Work 部门

## 验证部署

```bash
# 测试 Bridge 服务
./test-bridge.sh

# 手动检查
curl http://localhost:8080/health

# 查看容器
docker ps
```

## 配置 CEO 连接

在云端 CEO 的 `~/.openclaw/skills/agent-bridge/config.json` 添加：

```json
{
  "peers": {
    "ray-hr": "http://100.92.164.88:8080",
    "ray-work-game": "http://100.92.164.88:8081"
  }
}
```

## 下一步

- 阅读 [架构设计](architecture/overview.md)
- 了解 [Bridge API](api/bridge.md)
- 查看 [部署指南](guides/deployment.md)
