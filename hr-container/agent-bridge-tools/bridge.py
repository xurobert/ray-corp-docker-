import json
import requests
import time
import uuid
from datetime import datetime

class AgentBridge:
    CONFIG_PATH = "~/.openclaw/skills/agent-bridge/config.json"
    LOG_PATH = "~/.openclaw/logs/agent-bridge.log"
    ACK_TIMEOUT = 10  # 等待确认超时时间（秒）
    
    def __init__(self):
        self.config = self._load_config()
        
    def _load_config(self):
        import os
        path = os.path.expanduser(self.CONFIG_PATH)
        if os.path.exists(path):
            with open(path) as f:
                return json.load(f)
        return {"agent_id": "unknown", "peers": {}}
    
    def _log(self, record):
        """记录审计日志"""
        import os
        log_dir = os.path.expanduser("~/.openclaw/logs")
        os.makedirs(log_dir, exist_ok=True)
        
        log_file = os.path.expanduser(self.LOG_PATH)
        record["timestamp"] = datetime.now().isoformat()
        
        with open(log_file, "a") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    
    def send_command(self, target: str, command: str, params: dict = None, wait_ack: bool = True) -> dict:
        """
        向目标 Agent 发送命令，可选等待确认
        
        Args:
            target: 目标 Agent ID
            command: 命令类型 (ping/type/exec/status)
            params: 命令参数
            wait_ack: 是否等待确认（默认True）
            
        Returns:
            {
                "success": True/False,
                "message_id": "uuid",
                "ack": {"received": True, "processed": True},
                "response": {...},
                "error": "..."
            }
        """
        if target not in self.config.get("peers", {}):
            return {"success": False, "error": f"Unknown target: {target}"}
        
        message_id = str(uuid.uuid4())[:8]
        target_url = self.config["peers"][target]
        
        payload = {
            "message_id": message_id,
            "from": self.config.get("agent_id", "unknown"),
            "to": target,
            "command": command,
            "params": params or {},
            "require_ack": wait_ack,
            "timestamp": datetime.now().isoformat()
        }
        
        self._log({
            "type": "sent",
            "message_id": message_id,
            "from": payload["from"],
            "to": target,
            "command": command,
            "status": "pending"
        })
        
        try:
            resp = requests.post(
                f"{target_url}/cmd",
                json=payload,
                headers={"X-Agent-Token": self.config.get("bridge_auth_token", "")},
                timeout=self.ACK_TIMEOUT if wait_ack else 5
            )
            
            if resp.status_code != 200:
                self._log({
                    "type": "sent",
                    "message_id": message_id,
                    "status": "failed",
                    "error": f"HTTP {resp.status_code}"
                })
                return {
                    "success": False,
                    "message_id": message_id,
                    "error": f"Target returned HTTP {resp.status_code}"
                }
            
            result = resp.json()
            
            if wait_ack:
                if not result.get("ack", False):
                    self._log({
                        "type": "sent",
                        "message_id": message_id,
                        "status": "no_ack",
                        "response": result
                    })
                    return {
                        "success": False,
                        "message_id": message_id,
                        "error": "Target did not send ACK",
                        "response": result
                    }
                
                self._log({
                    "type": "sent",
                    "message_id": message_id,
                    "status": "ack_received",
                    "ack_details": result.get("ack_details", {}),
                    "response": result.get("result", {})
                })
                
                return {
                    "success": True,
                    "message_id": message_id,
                    "ack": {
                        "received": True,
                        "processed": result.get("ack_details", {}).get("processed", False),
                        "processing_time_ms": result.get("ack_details", {}).get("processing_time_ms", 0)
                    },
                    "response": result.get("result", {})
                }
            else:
                self._log({
                    "type": "sent",
                    "message_id": message_id,
                    "status": "async_sent",
                    "response": result
                })
                return {
                    "success": True,
                    "message_id": message_id,
                    "mode": "async",
                    "note": "Command sent without waiting for ACK"
                }
                
        except requests.exceptions.Timeout:
            self._log({
                "type": "sent",
                "message_id": message_id,
                "status": "timeout",
                "error": f"No ACK within {self.ACK_TIMEOUT}s"
            })
            return {
                "success": False,
                "message_id": message_id,
                "error": f"ACK timeout after {self.ACK_TIMEOUT}s"
            }
            
        except Exception as e:
            self._log({
                "type": "sent",
                "message_id": message_id,
                "status": "error",
                "error": str(e)
            })
            return {
                "success": False,
                "message_id": message_id,
                "error": str(e)
            }

# 注册工具
bridge = AgentBridge()
send_command = bridge.send_command
