# 故障排查

常见问题及解决方案

## 部署问题

### Docker 未安装

**症状**: `./deploy.sh` 提示 "Docker 未安装"

**解决**:
```bash
brew install --cask orbstack
# 或
brew install --cask docker
```

### agent-bridge 工具缺失

**症状**: "未找到 agent-bridge 工具"

**解决**:
```bash
# 从 CEO Agent 复制
scp -r ceo:~/.openclaw/skills/agent-bridge/tools/* \
      hr-container/agent-bridge-tools/

# 确认文件存在
ls hr-container/agent-bridge-tools/server.py
```

## 启动问题

### HR 容器无法启动

**检查日志**:
```bash
docker-compose logs ray-hr
```

**常见问题**:

1. **端口冲突**
   ```
   bind: address already in use
   ```
   解决:
   ```bash
   lsof -i :8080
   kill -9 <PID>
   ```

2. **Docker 权限不足**
   ```
   permission denied while trying to connect to Docker daemon
   ```
   解决: 确保挂载了 docker.sock
   ```yaml
   volumes:
     - /var/run/docker.sock:/var/run/docker.sock
   ```

### Bridge 服务未启动

**检查**:
```bash
docker exec ray-hr curl http://localhost:8080/health
```

**解决**:
```bash
# 手动启动 Bridge
docker exec ray-hr python3 \
  /root/.openclaw/skills/agent-bridge/tools/server.py \
  --port 8080 --agent-id ray-hr
```

## 网络问题

### CEO 无法连接 HR

**检查 Tailscale**:
```bash
# 在 Mac M4 上
tailscale status

# 在 CEO Agent 上
ping 100.92.164.88  # Mac M4 的 Tailscale IP
```

**检查端口**:
```bash
# 在 Mac M4 上
nc -zv 100.92.164.88 8080
```

**防火墙**:
```bash
# Mac 防火墙设置
sudo /usr/libexec/ApplicationFirewall/socketfilterfw \
  --add /usr/local/bin/docker
```

### Work 容器无法创建

**检查**:
```bash
# 进入 HR 容器
docker exec -it ray-hr bash

# 测试 Docker 权限
docker ps
docker run hello-world
```

**解决**:
```bash
# 重启 HR 容器
docker-compose restart ray-hr
```

## 通信问题

### Bridge 返回 401 Unauthorized

**原因**: Token 不匹配

**解决**:
```bash
# 检查配置
docker exec ray-hr cat /root/.openclaw/skills/agent-bridge/config.json

# 确保 CEO 使用相同的 token
```

### Bridge 返回 500 Internal Error

**查看日志**:
```bash
docker exec ray-hr tail -50 /var/log/bridge-server.log
```

## 性能问题

### 内存不足

**症状**: 容器频繁重启，系统变慢

**检查**:
```bash
docker stats
```

**解决**:
```bash
# 限制容器内存
# 在 docker-compose.yml 中添加:
deploy:
  resources:
    limits:
      memory: 2G
```

### 磁盘空间不足

**检查**:
```bash
df -h
docker system df
```

**清理**:
```bash
# 清理 Docker
docker system prune -a

# 清理日志
docker exec ray-hr truncate -s 0 /var/log/*.log
```

## 调试技巧

### 进入容器调试

```bash
# HR 容器
docker exec -it ray-hr bash

# Work 容器
docker exec -it ray-work-game bash
```

### 手动测试 Bridge

```bash
# 在 Mac M4 上
curl -X POST http://localhost:8080/cmd \
  -H "Content-Type: application/json" \
  -H "X-Agent-Token: ray-corp-secret-2024" \
  -d '{"message_id":"test","from":"test","command":"ping","params":{}}'
```

### 查看所有日志

```bash
# 实时查看
docker-compose logs -f

# 查看特定容器
docker-compose logs ray-hr

# 查看 Bridge 日志
docker exec ray-hr tail -f /var/log/bridge-server.log
```

## 获取帮助

如果以上方法都无法解决问题：

1. 收集日志: `docker-compose logs > logs.txt`
2. 收集配置: `cat docker-compose.yml > config.txt`
3. 提交 Issue: https://github.com/xurobert/ray-corp-docker/issues
