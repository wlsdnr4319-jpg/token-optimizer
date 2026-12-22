import json
import sys
from collections import Counter

def parse_transcript(path):
    responses = {}  # message.id -> 응답 기록

    with open(path, encoding="utf-8") as f:
        for line in f:
            event = json.loads(line)
            if event.get("type") != "assistant":
                continue

            msg = event["message"]
            msg_id = msg["id"]
            tools = [c["name"] for c in msg.get("content", []) if c.get("type") == "tool_use"]

            if msg_id in responses:
                # 같은 응답의 다른 블록: 도구 목록만 이어 붙이고 usage는 다시 세지 않는다
                responses[msg_id]["tools"].extend(tools)
                continue

            usage = msg.get("usage", {})
            responses[msg_id] = {
                "id": msg_id,
                "timestamp": event.get("timestamp"),
                "model": msg.get("model"),
                "is_sidechain": event.get("isSidechain", False),
                "input": usage.get("input_tokens", 0),
                "cache_write": usage.get("cache_creation_input_tokens", 0),
                "cache_read": usage.get("cache_read_input_tokens", 0),
                "output": usage.get("output_tokens", 0),
                "tools": tools,
            }

    return list(responses.values())


def naive_total(path):
    total = 0
    with open(path, encoding="utf-8") as f:
        for line in f:
            event = json.loads(line)
            if event.get("type") == "assistant":
                u = event["message"].get("usage", {})
                total += u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0) \
                       + u.get("cache_read_input_tokens", 0) + u.get("output_tokens", 0)
    return total



if __name__ == "__main__":
    path = sys.argv[1]
    rs = parse_transcript(path)

    keys = ["input", "cache_write", "cache_read", "output"]
    sums = {k: sum(r[k] for r in rs) for k in keys}
    tool_counts = Counter(t for r in rs for t in r["tools"])

    print(f"응답 수: {len(rs)}")
    for k in keys:
        print(f"  {k:12} {sums[k]:>12,}")
    print(f"  {'합계':12} {sum(sums.values()):>12,}")
    print(f"  {'중복 포함':10} {naive_total(path):>12,}  (비교용)")
    print("도구 호출:")
    for name, n in tool_counts.most_common():
        print(f"  {name:20} {n}")