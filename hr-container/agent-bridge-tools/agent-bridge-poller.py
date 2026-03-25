#!/usr/bin/env python3
"""
Agent Bridge 消息轮询器
定期检查 outbox 目录，调用 message 工具发送消息
"""

import json
import os
import glob
import time
from datetime import datetime

OUTBOX_PATH = "~/.openclaw/agents/{agent_id}/outbox/"
LOG_PATH = "~/.openclaw/logs/agent-bridge-poller.log"

def get_outbox_path(agent_id):
    return os.path.expanduser(OUTBOX_PATH.format(agent_id=agent_id))

def log(message):
    """记录日志"""
    log_file = os.path.expanduser(LOG_PATH)
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(log_file, "a") as f:
        f.write(f"[{timestamp}] {message}\n")
    print(message)

def send_message(text: str) -> bool:
    """
    调用 OpenClaw message 工具发送消息
    注意：这个函数需要在 OpenClaw Agent 环境中运行
    """
    try:
        # 方案1：直接调用 tools.message (如果在 Agent 进程中)
        # from tools import message
        # message(action="send", message=text)
        
        # 方案2：写入特殊文件，由 Agent 主进程识别
        # 因为无法直接调用 tool，我们标记为待发送
        pending_file = os.path.expanduser(f"~/.openclaw/pending_messages/{int(time.time())}.json")
        os.makedirs(os.path.dirname(pending_file), exist_ok=True)
        with open(pending_file, "w") as f:
            json.dump({
                "text": text,
                "timestamp": datetime.now().isoformat(),
                "status": "pending"
            }, f)
        return True
    except Exception as e:
        log(f"Failed to queue message: {e}")
        return False

def poll_once(agent_id: str):
    """轮询一次 outbox"""
    outbox = get_outbox_path(agent_id)
    
    if not os.path.exists(outbox):
        return 0
    
    pattern = os.path.join(outbox, "*.json")
    files = glob.glob(pattern)
    
    processed = 0
    for filepath in sorted(files, key=os.path.getmtime):
        try:
            with open(filepath, "r") as f:
                data = json.load(f)
            
            if data.get("type") == "send_message":
                text = data.get("text", "")
                from_agent = data.get("from", "unknown")
                
                log(f"Processing message from {from_agent}: {text[:50]}...")
                
                # 发送消息（实际调用需要 Agent 环境）
                if send_message(text):
                    log(f"  -> Queued for delivery")
                    # 移动到 sent 目录
                    sent_dir = os.path.join(outbox, "sent")
                    os.makedirs(sent_dir, exist_ok=True)
                    sent_path = os.path.join(sent_dir, os.path.basename(filepath))
                    os.rename(filepath, sent_path)
                    processed += 1
                else:
                    log(f"  -> Failed to queue")
            else:
                # 未知类型，移到 error
                error_dir = os.path.join(outbox, "error")
                os.makedirs(error_dir, exist_ok=True)
                error_path = os.path.join(error_dir, os.path.basename(filepath))
                os.rename(filepath, error_path)
                
        except Exception as e:
            log(f"Error processing {filepath}: {e}")
    
    return processed

def main():
    """主循环"""
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--agent-id", required=True, help="Agent ID")
    parser.add_argument("--interval", type=int, default=5, help="Poll interval in seconds")
    parser.add_argument("--once", action="store_true", help="Run once and exit")
    args = parser.parse_args()
    
    log(f"Agent Bridge Poller started for {args.agent_id}")
    log(f"Polling interval: {args.interval}s")
    log(f"Outbox: {get_outbox_path(args.agent_id)}")
    
    try:
        while True:
            processed = poll_once(args.agent_id)
            if processed > 0:
                log(f"Processed {processed} messages")
            
            if args.once:
                break
            
            time.sleep(args.interval)
    except KeyboardInterrupt:
        log("Poller stopped")

if __name__ == "__main__":
    main()
