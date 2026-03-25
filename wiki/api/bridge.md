# Bridge API 文档

Agent Bridge HTTP 接口规范

## Base URL

```
http://localhost:8080
```

## 认证

所有请求需要携带 Header：
```
X-Agent-Token: ray-corp-secret-2024
```

## 端点

### POST /cmd

执行命令

**请求体：**
```json
{
  "message_id": "unique-id",
  "from": "sender-agent",
  "command": "query",
  "params": {
    "topic": "status",
    "question": "工作部门状态"
  },
  "require_ack": true
}
```

**响应：**
```json
{
  "ack": true,
  "ack_details": {
    "received_at": "2026-03-25T15:00:00",
    "processed": true,
    "processing_time_ms": 2,
    "by_agent": "ray-hr"
  },
  "message_id": "unique-id",
  "result": {
    "status": "ok",
    "departments": [
      {"name": "game", "status": "running"},
      {"name": "test", "status": "running"}
    ]
  }
}
```

### GET /health

健康检查

**响应：**
```json
{
  "status": "ok",
  "agent_id": "ray-hr",
  "ack_enabled": true,
  "inbox_count": 5,
  "timestamp": "2026-03-25T15:00:00"
}
```

### GET /inbox

列出所有消息

**响应：**
```json
{
  "messages": [...],
  "count": 5
}
```

## 命令详解

### query - 查询信息

用于查询状态、资产、任务等。

**参数：**
- `topic`: 查询主题 (status/assets/task)
- `question`: 具体问题
- `context`: 查询上下文

**示例：**
```bash
curl -X POST http://localhost:8080/cmd \
  -H "Content-Type: application/json" \
  -H "X-Agent-Token: ray-corp-secret-2024" \
  -d '{
    "message_id": "query-001",
    "from": "ray-ceo",
    "command": "query",
    "params": {
      "topic": "status",
      "question": "有哪些工作部门在运行"
    }
  }'
```

### exec - 执行命令

执行 Docker 命令或其他 shell 命令。

**参数：**
- `cmd`: 要执行的命令
- `timeout`: 超时时间（秒）

**示例：**
```bash
curl -X POST http://localhost:8080/cmd \
  -H "Content-Type: application/json" \
  -H "X-Agent-Token: ray-corp-secret-2024" \
  -d '{
    "message_id": "exec-001",
    "from": "ray-ceo",
    "command": "exec",
    "params": {
      "cmd": "docker ps --format '{{.Names}}'"
    }
  }'
```

### chat - 对话交互

发送消息，可包含任务描述。

**参数：**
- `message`: 消息内容
- `session_id`: 会话ID
- `reply_required`: 是否需要回复

**示例：**
```bash
curl -X POST http://localhost:8080/cmd \
  -H "Content-Type: application/json" \
  -H "X-Agent-Token: ray-corp-secret-2024" \
  -d '{
    "message_id": "chat-001",
    "from": "ray-ceo",
    "command": "chat",
    "params": {
      "message": "请创建一个新的游戏工作室容器",
      "session_id": "ceo-session-001"
    }
  }'
```

### ping - 心跳检测

检查服务是否存活。

**响应：**
```json
{"pong": true, "timestamp": "..."}
```

### status - 状态查询

获取系统运行状态。

**响应：**
```json
{
  "status": "ok",
  "agent_id": "ray-hr",
  "gateway_running": true,
  "bridge_running": true,
  "timestamp": "..."
}
```

## Python 调用示例

```python
from bridge import send_command

# 查询 HR 状态
result = send_command(
    target="ray-hr",
    command="query",
    params={
        "topic": "status",
        "question": "工作部门运行状态"
    },
    target_url="http://mac-m4:8080"
)

print(result['result']['answer'])
```
