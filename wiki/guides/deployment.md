# 部署指南

生产环境部署 Mac M4 Agent 集群

## 系统要求

- **硬件**: Mac Mini M4, 16GB+ RAM, 256GB+ SSD
- **系统**: macOS Sonoma 14.0+
- **网络**: 稳定的互联网连接（用于 Tailscale）

## 安装步骤

### 1. 安装 Docker

```bash
# 安装 Homebrew（如果没有）
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# 安装 OrbStack
brew install --cask orbstack

# 启动 OrbStack
open -a OrbStack
```

### 2. 配置 Tailscale（推荐）

```bash
# 安装 Tailscale
brew install tailscale

# 启动服务
sudo tailscaled &

# 登录
sudo tailscale up

# 获取 IP
tailscale ip -4
# 输出: 100.92.164.88
```

### 3. 下载项目

```bash
cd ~/Documents
mkdir -p ray-corp
cd ray-corp

git clone https://github.com/xurobert/ray-corp-docker.git
cd ray-corp-docker
```

### 4. 准备 agent-bridge

```bash
# 如果 CEO Agent 已经配置好 agent-bridge，复制过来
scp -r ceo-agent:~/.openclaw/skills/agent-bridge/tools/* \
      hr-container/agent-bridge-tools/

# 或者手动下载最新版本
curl -L https://github.com/xurobert/agent-bridge/archive/main.tar.gz | \
  tar xz --strip-components=2 -C hr-container/agent-bridge-tools/
```

### 5. 配置环境变量

```bash
cp .env.example .env

# 编辑 .env
nano .env
```

修改以下配置：
```bash
# 飞书配置
FEISHU_APP_ID=cli_xxx
FEISHU_APP_SECRET=your-secret

# WebDAV 密码
WEBDAV_PASSWORD=your-secure-password

# Bridge Token（重要！修改默认值）
BRIDGE_AUTH_TOKEN=your-secret-token
```

### 6. 部署

```bash
# 一键部署
./deploy.sh

# 查看状态
docker-compose ps

# 查看日志
docker-compose logs -f
```

### 7. 验证

```bash
# 测试 Bridge
./test-bridge.sh

# 手动检查
curl http://localhost:8080/health

# 检查 Docker 权限
docker exec ray-hr docker ps
```

## 配置 CEO 连接

在云端 CEO Agent 上：

```bash
# 编辑 Bridge 配置
nano ~/.openclaw/skills/agent-bridge/config.json
```

添加 M4 的 peers：
```json
{
  "agent_id": "ray-ceo",
  "bridge_auth_token": "your-secret-token",
  "peers": {
    "ray-hr": "http://100.92.164.88:8080",
    "ray-work-game": "http://100.92.164.88:8081",
    "ray-work-test": "http://100.92.164.88:8082"
  }
}
```

测试连接：
```python
from bridge import send_command

result = send_command(
    target="ray-hr",
    command="ping",
    target_url="http://100.92.164.88:8080"
)

print(result)  # {'pong': True}
```

## 升级

```bash
# 拉取最新代码
git pull

# 重建镜像
docker-compose build --no-cache

# 重启服务
docker-compose down
docker-compose up -d

# 验证
./test-bridge.sh
```

## 备份

```bash
# 备份数据目录
tar czf backup-$(date +%Y%m%d).tar.gz data/ shared/

# 备份到 NAS
rsync -avz data/ shared/ user@nas:/backup/ray-corp/
```

## 安全建议

1. **修改默认 Token**: 不要使用 `ray-corp-secret-2024`
2. **使用 Tailscale**: 避免直接暴露端口到公网
3. **启用防火墙**: Mac 系统偏好设置 > 安全性
4. **定期更新**: 及时更新 Docker 镜像和基础系统
5. **日志审计**: 定期检查 `/var/log/bridge-*.log`

## 性能优化

```bash
# 限制容器资源（在 docker-compose.yml 中添加）
deploy:
  resources:
    limits:
      cpus: '2'
      memory: 4G
    reservations:
      cpus: '1'
      memory: 2G
```
