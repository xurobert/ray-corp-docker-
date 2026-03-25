#!/usr/bin/env python3
"""
Agent Bridge HTTP 服务端 (带 ACK 确认 + 完整消息保存)
接收其他 Agent 的命令并执行，保存完整消息内容和处理结果
"""

import json
import time
import argparse
import subprocess
import os
from datetime import datetime
from flask import Flask, request, jsonify

app = Flask(__name__)

AGENT_ID = "unknown"
LOG_PATH = "~/.openclaw/logs/agent-bridge.log"
CONFIG_PATH = "~/.openclaw/skills/agent-bridge/config.json"
INBOX_PATH = "~/.openclaw/agents/{agent_id}/inbox"

def load_config():
    """加载配置文件"""
    path = os.path.expanduser(CONFIG_PATH)
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    return {"agent_id": "unknown", "peers": {}, "openclaw_api": {}, "bridge_auth_token": None}

def get_inbox_path():
    """获取 inbox 目录路径"""
    return os.path.expanduser(INBOX_PATH.format(agent_id=AGENT_ID))

def ensure_inbox_exists():
    """确保 inbox 目录存在"""
    inbox_dir = get_inbox_path()
    os.makedirs(inbox_dir, exist_ok=True)
    return inbox_dir

def save_message(message_id, from_agent, command, params, received_at):
    """保存接收的消息到 inbox"""
    inbox_dir = ensure_inbox_exists()
    message_file = os.path.join(inbox_dir, f"{message_id}.json")
    
    message_data = {
        "type": "received",
        "message_id": message_id,
        "from": from_agent,
        "to": AGENT_ID,
        "command": command,
        "params": params,
        "received_at": received_at,
        "status": "received"
    }
    
    with open(message_file, 'w', encoding='utf-8') as f:
        json.dump(message_data, f, ensure_ascii=False, indent=2)
    
    return message_file

def save_result(message_id, result, processing_time, executed_at):
    """保存处理结果到 inbox"""
    inbox_dir = get_inbox_path()
    message_file = os.path.join(inbox_dir, f"{message_id}.json")
    
    # 如果消息文件存在，更新它
    if os.path.exists(message_file):
        with open(message_file, 'r', encoding='utf-8') as f:
            message_data = json.load(f)
    else:
        message_data = {"message_id": message_id}
    
    message_data.update({
        "status": "executed",
        "result": result,
        "processing_time_ms": processing_time,
        "executed_at": executed_at
    })
    
    with open(message_file, 'w', encoding='utf-8') as f:
        json.dump(message_data, f, ensure_ascii=False, indent=2)
    
    return message_file

def log_record(record):
    """记录审计日志（包含完整内容）"""
    log_dir = os.path.expanduser("~/.openclaw/logs")
    os.makedirs(log_dir, exist_ok=True)
    
    log_file = os.path.expanduser(LOG_PATH)
    record["timestamp"] = datetime.now().isoformat()
    record["receiver"] = AGENT_ID
    
    with open(log_file, "a", encoding='utf-8') as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")

def execute_command(cmd_type, params, message_id, from_agent):
    """执行命令，返回结果，并保存完整记录"""
    start_time = time.time()
    received_at = datetime.now().isoformat()
    
    # 1. 先保存接收的消息（包含 params）
    save_message(message_id, from_agent, cmd_type, params, received_at)
    
    try:
        if cmd_type == "ping":
            result = {"status": "ok", "pong": True}
            
        elif cmd_type == "type":
            text = params.get("text", "")
            
            # 调用 OpenClaw Gateway 发送消息
            try:
                config = load_config()
                oc_config = config.get("openclaw_api", {})
                if not oc_config.get("base_url"):
                    result = {
                        "status": "error",
                        "error": "OpenClaw API not configured",
                        "note": "Please set openclaw_api in config.json"
                    }
                else:
                    import requests
                    headers = {}
                    if oc_config.get("auth_type") == "bearer" and oc_config.get("token"):
                        headers["Authorization"] = f"Bearer {oc_config['token']}"
                    
                    # 尝试调用 Gateway API
                    resp = requests.post(
                        f"{oc_config['base_url']}{oc_config.get('message_endpoint', '/api/v1/message')}",
                        json={"text": text},
                        headers=headers,
                        timeout=oc_config.get("timeout", 10)
                    )
                    
                    if resp.status_code == 200:
                        result = {
                            "status": "ok",
                            "action": "type",
                            "text": text,
                            "gateway_response": resp.json() if resp.text else {}
                        }
                    else:
                        result = {
                            "status": "error",
                            "error": f"Gateway returned {resp.status_code}",
                            "response": resp.text[:200]
                        }
            except Exception as e:
                result = {
                    "status": "error",
                    "error": str(e),
                    "note": "Failed to send message via OpenClaw Gateway"
                }
            
        elif cmd_type == "exec":
            cmd = params.get("cmd", "")
            if not cmd:
                result = {"status": "error", "error": "No command provided"}
            else:
                result_obj = subprocess.run(
                    cmd, shell=True, capture_output=True, text=True, timeout=60
                )
                result = {
                    "status": "ok" if result_obj.returncode == 0 else "error",
                    "stdout": result_obj.stdout,
                    "stderr": result_obj.stderr,
                    "returncode": result_obj.returncode
                }
            
        elif cmd_type == "status":
            import psutil
            result = {
                "status": "ok",
                "agent_id": AGENT_ID,
                "cpu_percent": psutil.cpu_percent(interval=0.1),
                "memory_percent": psutil.virtual_memory().percent,
                "timestamp": datetime.now().isoformat()
            }
            
        elif cmd_type == "query":
            # 情报查询命令 - 真正查询记忆库
            topic = params.get("topic", "")
            question = params.get("question", "")
            context = params.get("context", [])
            
            # 真正搜索记忆文件
            answer = ""
            data_source = "memory"
            search_results = []
            
            try:
                # 定义记忆文件路径
                memory_base = "/root/.openclaw/workspaces/ray-briefing"
                memory_files = {
                    "daily": f"{memory_base}/memory/2026-03-25.md",
                    "task": f"{memory_base}/memory/task-log.json",
                    "agent_bridge": f"{memory_base}/memory/agent-bridge-rules.md",
                    "user": f"{memory_base}/USER.md",
                    "soul": f"{memory_base}/SOUL.md"
                }
                
                # 读取所有记忆内容
                all_content = {}
                for name, filepath in memory_files.items():
                    if os.path.exists(filepath):
                        try:
                            with open(filepath, 'r', encoding='utf-8') as f:
                                all_content[name] = f.read()
                        except:
                            all_content[name] = ""
                
                # 关键词提取和搜索
                question_lower = question.lower()
                keywords = []
                
                # 提取关键词
                if "食物" in question or "吃" in question:
                    keywords.extend(["食物", "吃", "喜欢", "讨厌", "口味"])
                if "不喜欢" in question or "讨厌" in question:
                    keywords.extend(["讨厌", "不喜欢", "反感", "厌恶"])
                if "喜欢" in question or "爱吃" in question:
                    keywords.extend(["喜欢", "爱吃", "偏好", "最爱"])
                if "X" in question:
                    keywords.append("X")
                
                # 在记忆内容中搜索
                matches = []
                for source, content in all_content.items():
                    content_lower = content.lower()
                    for keyword in keywords:
                        if keyword in content_lower:
                            # 找到关键词所在行的上下文
                            lines = content.split('\n')
                            for i, line in enumerate(lines):
                                if keyword in line.lower():
                                    # 获取前后3行作为上下文
                                    start = max(0, i-2)
                                    end = min(len(lines), i+3)
                                    context_lines = '\n'.join(lines[start:end])
                                    matches.append({
                                        "source": source,
                                        "keyword": keyword,
                                        "context": context_lines.strip()
                                    })
                
                if matches:
                    # 找到匹配的内容
                    unique_contexts = []
                    seen = set()
                    for m in matches[:5]:  # 最多取5个匹配
                        key = f"{m['source']}:{m['context'][:50]}"
                        if key not in seen:
                            seen.add(key)
                            unique_contexts.append(m)
                    
                    answer_parts = [f"找到 {len(unique_contexts)} 条相关记忆："]
                    for i, m in enumerate(unique_contexts, 1):
                        answer_parts.append(f"\n【来源：{m['source']}】(匹配关键词：{m['keyword']})")
                        answer_parts.append(m['context'])
                    
                    answer = '\n'.join(answer_parts)
                else:
                    # 没有直接匹配，返回记忆库摘要
                    available_sources = [k for k, v in all_content.items() if v]
                    answer = f"未找到与 '{question}' 直接相关的记忆。\n\n已搜索的记忆源：{', '.join(available_sources)}\n\n建议：补充相关信息到记忆库。"
                    
            except Exception as e:
                answer = f"查询记忆库时出错：{str(e)}"
                data_source = "error"
            
            result = {
                "status": "ok",
                "query_type": "memory_search",
                "topic": topic,
                "question": question,
                "keywords": keywords if 'keywords' in dir() else [],
                "answer": answer,
                "matches_count": len(matches) if 'matches' in dir() else 0,
                "data_source": data_source,
                "timestamp": datetime.now().isoformat()
            }
            
        elif cmd_type == "chat":
            # 文本沟通命令 - 双向对话
            message = params.get("message", "")
            session_id = params.get("session_id", message_id)
            reply_required = params.get("reply_required", True)
            
            # 这里应该调用实际的对话逻辑
            # 目前返回示例响应
            result = {
                "status": "ok",
                "session_id": session_id,
                "received_message": message,
                "reply": f"收到消息：'{message}'",
                "reply_required": reply_required,
                "timestamp": datetime.now().isoformat()
            }
            
        else:
            result = {"status": "error", "error": f"Unknown command: {cmd_type}"}
            
    except subprocess.TimeoutExpired:
        result = {"status": "error", "error": "Command execution timeout"}
    except Exception as e:
        result = {"status": "error", "error": str(e)}
    
    processing_time = int((time.time() - start_time) * 1000)
    executed_at = datetime.now().isoformat()
    
    # 2. 保存处理结果
    save_result(message_id, result, processing_time, executed_at)
    
    # 3. 记录完整日志（包含 params 和 result）
    log_record({
        "type": "executed",
        "message_id": message_id,
        "command": cmd_type,
        "params": params,  # ← 新增：记录完整参数
        "result": result,   # ← 新增：记录完整结果
        "result_status": result.get("status"),
        "processing_time_ms": processing_time,
        "executed_at": executed_at,
        "saved_to": f"{get_inbox_path()}/{message_id}.json"
    })
    
    return result, processing_time

@app.before_request
def verify_token():
    """验证请求 token"""
    if request.endpoint == 'health':
        return  # health 检查不需要认证
    
    config = load_config()
    expected_token = config.get("bridge_auth_token")
    
    if expected_token:
        provided = request.headers.get("X-Agent-Token")
        if provided != expected_token:
            return jsonify({"ack": False, "error": "Unauthorized"}), 401

@app.route('/cmd', methods=['POST'])
def receive_command():
    """接收命令入口，立即返回 ACK"""
    data = request.json
    if not data:
        return jsonify({"ack": False, "error": "No JSON payload"}), 400
    
    message_id = data.get("message_id", "unknown")
    from_agent = data.get("from", "unknown")
    command = data.get("command")
    params = data.get("params", {})
    
    # 记录接收日志（包含完整内容）
    log_record({
        "type": "received",
        "message_id": message_id,
        "from": from_agent,
        "to": AGENT_ID,
        "command": command,
        "params": params,  # ← 新增：记录完整参数
        "require_ack": data.get("require_ack", True),
        "saved_to": f"{get_inbox_path()}/{message_id}.json"
    })
    
    result, processing_time = execute_command(command, params, message_id, from_agent)
    
    response = {
        "ack": True,
        "ack_details": {
            "received_at": datetime.now().isoformat(),
            "processed": True,
            "processing_time_ms": processing_time,
            "by_agent": AGENT_ID,
            "saved_to": f"{get_inbox_path()}/{message_id}.json"
        },
        "message_id": message_id,
        "result": result
    }
    
    return jsonify(response)

@app.route('/inbox', methods=['GET'])
def list_inbox():
    """列出 inbox 中的所有消息"""
    try:
        inbox_dir = get_inbox_path()
        if not os.path.exists(inbox_dir):
            return jsonify({"messages": [], "count": 0})
        
        messages = []
        for filename in sorted(os.listdir(inbox_dir)):
            if filename.endswith('.json'):
                filepath = os.path.join(inbox_dir, filename)
                with open(filepath, 'r', encoding='utf-8') as f:
                    messages.append(json.load(f))
        
        return jsonify({
            "messages": messages,
            "count": len(messages),
            "inbox_path": inbox_dir
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/inbox/<message_id>', methods=['GET'])
def get_message(message_id):
    """获取特定消息的详细内容"""
    try:
        inbox_dir = get_inbox_path()
        message_file = os.path.join(inbox_dir, f"{message_id}.json")
        
        if not os.path.exists(message_file):
            return jsonify({"error": "Message not found"}), 404
        
        with open(message_file, 'r', encoding='utf-8') as f:
            message_data = json.load(f)
        
        return jsonify(message_data)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/health', methods=['GET'])
def health():
    """健康检查"""
    inbox_dir = get_inbox_path()
    inbox_count = 0
    if os.path.exists(inbox_dir):
        inbox_count = len([f for f in os.listdir(inbox_dir) if f.endswith('.json')])
    
    return jsonify({
        "status": "ok",
        "agent_id": AGENT_ID,
        "ack_enabled": True,
        "inbox_count": inbox_count,
        "inbox_path": inbox_dir,
        "timestamp": datetime.now().isoformat()
    })

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Agent Bridge Server (Full Message Save)')
    parser.add_argument('--port', type=int, default=8080, help='Listen port')
    parser.add_argument('--agent-id', type=str, default="unknown", help='Agent ID')
    parser.add_argument('--debug', action='store_true', help='Enable debug mode')
    args = parser.parse_args()
    
    AGENT_ID = args.agent_id
    
    # 确保 inbox 目录存在
    ensure_inbox_exists()
    
    print(f"🔌 Agent Bridge Server (ACK + Full Message Save)")
    print(f"   Agent ID: {AGENT_ID}")
    print(f"   Port: {args.port}")
    print(f"   Log: {LOG_PATH}")
    print(f"   Inbox: {get_inbox_path()}")
    print(f"   Debug: {args.debug}")
    print(f"   API: GET /inbox - 列出所有消息")
    print(f"   API: GET /inbox/<id> - 获取消息详情")
    print(f"   Ready to receive commands with full content saving\n")
    
    app.run(host='0.0.0.0', port=args.port, debug=args.debug)
