
## 4. utils.py

```python
import json
from typing import List, Dict

def safe_json_parse(text: str) -> Dict:
    """尝试从 LLM 输出中提取 JSON"""
    try:
        return json.loads(text)
    except:
        # 简单提取 {} 内的内容
        start = text.find("{")
        end = text.rfind("}") + 1
        if start != -1 and end != 0:
            try:
                return json.loads(text[start:end])
            except:
                pass
        return {}

def truncate_text(text: str, max_len: int = 200) -> str:
    return text[:max_len] + "..." if len(text) > max_len else text

def print_agent_step(agent_name: str, action: str, detail: str = ""):
    print(f"\n[ {agent_name} ] {action}")
    if detail:
        print(f"    └─ {detail[:100]}")s