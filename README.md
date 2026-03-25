# Mac M4 Docker Agent 架构（含 Bridge 通信）

Ray-Corp 本地部门 Docker 容器化部署方案

## 架构设计

```
┌─────────────────────────────────────────────────────────────────┐
│                        云端服务器                               │
│  ┌─────────────┐                                                │
│  │   CEO Agent │───Bridge HTTP───┐                              │
│  │  (ray-ceo)  │   端口 8080     │                              │
│  └─────────────┘                 │                              │
│                                  ▼                              │
│  调用: http://mac-m4:18790/cmd   (需要 Tailscale/公网IP)        │
│                                  │                              │
└──────────────────────────────────┼──────────────────────────────┘
                                   │
                                   ▼
┌─────────────────────────────────────────────────────────────────┐
│                     Mac Mini M4 (本地)                          │
│                                                                 │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │              ray-hr (HR容器)                             │   │
│  │  ┌─────────────────────────────────────────────────┐    │   │
│  │  │  OpenClaw Gateway: http://localhost:18790       │    │   │
│  │  │  Bridge Server:    http://localhost:8080        │    │   │
│  │  │                                                   │    │   │
│  │  │  接收来自 CEO 的命令:                             │    │   │
│  │  │  • query - 查询 HR 管理的状态                     │    │   │
│  │  │  • exec  - 执行任务（创建 Work 容器等）           │    │   │
│  │  │  • chat  - 对话/设置任务                          │    │   │
│  │  └─────────────────────────────────────────────────┘    │   │
│  │                                                           │   │
│  │  Docker CLI 权限                                          │   │
│  │  └── 可以创建/管理 Work 容器                              │   │
│  └──────────────────────┬────────────────────────────────────┘   │
│                         │                                       │
│            ┌────────────┼────────────┬────────────┐             │
│            ▼            ▼            ▼            ▼             │
│     ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐       │
│     │ray-work- │ │ray-work- │ │ray-work- │ │ray-work- │       │
│     │game      │ │test      │ │ai-rd     │ │qa-ci     │       │
│     ├──────────┤ ├──────────┤ ├──────────┤ ├──────────┤       │
│     │GW:18791  │ │GW:18792  │ │GW:18793  │ │GW:18794  │       │
│     │BR:8081   │ │BR:8082   │ │BR:8083   │ │BR:8084   │       │
│     └──────────┘ └──────────┘ └──────────┘ └──────────┘       │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

## Bridge 通信流程

### 1. CEO 给 HR 设置任务

```python
# 云端 CEO 调用
from bridge import send_command

# 查询 HR 状态
result = send_command(
    target="ray-hr",
    command="query",
    params={
        "topic": "status",
        "question": "工作部门运行状态"
    },
    target_url="http://mac-m4:8080"  # Mac M4 的 Bridge 地址
)

# 给 HR 设置任务
result = send_command(
    target="ray-hr",
    command="exec",
    params={
        "cmd": "docker run -d --name ray-work-new-dept ..."
    },
    target_url="http://mac-m4:8080"
)
```

### 2. HR 给 Work 部门设置任务

```python
# HR 容器内调用（自动在 start.sh 中执行）
from bridge import send_command

# 给游戏工作室设置任务
result = send_command(
    target="ray-work-game",
    command="exec",
    params={
        "cmd": "npm run build",
        "from": "hr",
        "task_id": "task-001"
    },
    target_url="http://ray-work-game:8080"  # Docker 内部网络
)
```

### 3. Work 向 HR 汇报状态

```python
# Work 容器内调用
from bridge import send_command

result = send_command(
    target="ray-hr",
    command="chat",
    params={
        "message": "任务 task-001 完成，结果：success",
        "session_id": "dept-game-report",
        "reply_required": False
    },
    target_url="http://ray-hr:8080"
)
```

## 端口映射

| 服务 | 容器 | 容器端口 | 主机端口 | 说明 |
|------|------|---------|---------|------|
| HR Gateway | ray-hr | 18790 | 18790 | OpenClaw Gateway |
| HR Bridge | ray-hr | 8080 | 8080 | Agent Bridge Server |
| Game Bridge | ray-work-game | 8080 | 8081 | 游戏工作室 Bridge |
| Test Bridge | ray-work-test | 8080 | 8082 | 测试工程部 Bridge |
| AI RD Bridge | ray-work-ai-rd | 8080 | 8083 | AI研发部 Bridge |
| QA CI Bridge | ray-work-qa-ci | 8080 | 8084 | QA CI Bridge |
| WebDAV | webdav | 80 | 8088 | 文件共享 |

## 网络访问

### 场景 1: Tailscale 网络（推荐）

```
云端 CEO (100.x.x.x) ──Tailscale──► Mac M4 (100.92.164.88)
                                    ├── HR Bridge: 8080
                                    ├── Game Bridge: 8081
                                    └── ...
```

**配置:**
```python
# CEO 调用
send_command(
    target="ray-hr",
    command="query",
    params={"question": "部门状态"},
    target_url="http://100.92.164.88:8080"  # Tailscale IP
)
```

### 场景 2: 公网访问（需要端口转发）

在路由器设置端口转发：
- 外部 8080 → Mac M4 8080 (HR Bridge)
- 外部 8081 → Mac M4 8081 (Game Bridge)
- ...

### 场景 3: 本地开发（同一网络）

```python
target_url="http://192.168.1.xxx:8080"  # Mac M4 局域网IP
```

## 快速开始

### 1. 安装 Docker

```bash
# Mac 安装 OrbStack（推荐）
brew install --cask orbstack

# 或 Docker Desktop
brew install --cask docker
```

### 2. 部署

```bash
cd ~/ray-corp/mac-m4-docker

# 创建目录
mkdir -p shared/{tasks,handoff,assets,files,status}
mkdir -p data/hr/{openclaw,agents}
mkdir -p logs/hr

# 启动（只启动 HR，Work 由 HR 自动创建）
docker-compose up -d

# 查看 HR 日志
docker-compose logs -f ray-hr
```

### 3. 验证 Bridge 服务

```bash
# 在 Mac 上测试 HR Bridge
curl http://localhost:8080/health

# 应该返回：
# {"status": "ok", "agent_id": "ray-hr", "inbox_count": 0}
```

### 4. 配置 CEO 连接

在云端 CEO 的 `~/.openclaw/skills/agent-bridge/config.json` 添加：

```json
{
  "peers": {
    "ray-hr": "http://100.92.164.88:8080",
    "ray-work-game": "http://100.92.164.88:8081"
  }
}
```

## 任务分配示例

### CEO 给 HR 分配任务

```python
# CEO 发送任务
result = send_command(
    target="ray-hr",
    command="chat",
    params={
        "message": "创建一个新的测试部门，运行测试套件",
        "session_id": "ceo-task-001"
    },
    target_url="http://100.92.164.88:8080"
)
```

### HR 自动转发给 Work

HR 的 `start.sh` 会自动：
1. 解析任务目标部门
2. 调用对应部门的 Bridge
3. 收集执行结果
4. 向 CEO 汇报

## 故障排查

```bash
# 检查 HR Bridge 是否运行
docker exec ray-hr curl http://localhost:8080/health

# 查看 Bridge 日志
docker exec ray-hr tail -f /var/log/bridge-server.log

# 检查 Work 容器
docker exec ray-hr docker ps

# 手动测试 Work Bridge
curl http://localhost:8081/health  # Game 部门

# 进入 HR 容器调试
docker exec -it ray-hr bash
```

## 安全建议

1. **Token 认证**: 修改默认的 `ray-corp-secret-2024`
2. **网络隔离**: 使用 Tailscale 而非公网暴露
3. **防火墙**: Mac 防火墙只开放必要端口
4. **日志审计**: 定期检查 `/var/log/bridge-*.log`
