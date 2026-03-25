#!/bin/bash

# Agent Bridge 快速测试脚本
# 用于验证 CEO → HR → Work 的通信链路

echo "🧪 Agent Bridge 通信测试"
echo "========================="
echo ""

HR_URL="${HR_URL:-http://localhost:8080}"
AUTH_TOKEN="${AUTH_TOKEN:-ray-corp-secret-2024}"

echo "HR Bridge URL: $HR_URL"
echo ""

# 测试 1: Health Check
echo "【测试 1】Health Check"
response=$(curl -s "$HR_URL/health" 2>/dev/null || echo '{"status": "error"}')
echo "  响应: $response"
echo ""

# 测试 2: Ping
echo "【测试 2】Ping 命令"
response=$(curl -s -X POST "$HR_URL/cmd" \
    -H "Content-Type: application/json" \
    -H "X-Agent-Token: $AUTH_TOKEN" \
    -d '{
        "message_id": "test-ping-'$(date +%s)'",
        "from": "test",
        "command": "ping",
        "params": {}
    }' 2>/dev/null || echo '{"ack": false}')
echo "  响应: $response"
echo ""

# 测试 3: Query (查询部门状态)
echo "【测试 3】Query 命令 - 查询部门状态"
response=$(curl -s -X POST "$HR_URL/cmd" \
    -H "Content-Type: application/json" \
    -H "X-Agent-Token: $AUTH_TOKEN" \
    -d '{
        "message_id": "test-query-'$(date +%s)'",
        "from": "test",
        "command": "query",
        "params": {
            "topic": "status",
            "question": "工作部门运行状态",
            "context": ["docker"]
        }
    }' 2>/dev/null || echo '{"ack": false}')
echo "  响应: $response"
echo ""

# 测试 4: Status
echo "【测试 4】Status 命令"
response=$(curl -s -X POST "$HR_URL/cmd" \
    -H "Content-Type: application/json" \
    -H "X-Agent-Token: $AUTH_TOKEN" \
    -d '{
        "message_id": "test-status-'$(date +%s)'",
        "from": "test",
        "command": "status",
        "params": {}
    }' 2>/dev/null || echo '{"ack": false}')
echo "  响应: $response"
echo ""

echo "========================="
echo "测试完成"
