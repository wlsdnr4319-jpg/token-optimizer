import json
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

from lang import tr
from pricing import cost_breakdown

CLAUDE_DIR = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")   # 한글이 없는 윈도우 코드페이지에서 출력이 죽지 않게


def parse_transcript(path):
    responses = {}  # message.id -> 응답 기록

    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue   # 빈 줄, 쓰는 중인 마지막 줄
            if event.get("type") != "assistant":
                continue

            msg = event["message"]
            msg_id = msg["id"]
            calls = [(c["name"], c.get("input", {})) for c in msg.get("content", []) if c.get("type") == "tool_use"]
            tools = [name for name, _ in calls]

            if msg_id in responses:
                # 같은 응답의 다른 블록: 도구 목록만 이어 붙이고 usage는 다시 세지 않는다
                responses[msg_id]["tools"].extend(tools)
                responses[msg_id]["calls"].extend(calls)   # 추가
                continue

            usage = msg.get("usage", {})
            responses[msg_id] = {
                "id": msg_id,
                "timestamp": event.get("timestamp"),
                "model": msg.get("model"),
                "is_sidechain": event.get("isSidechain", False),
                "input": usage.get("input_tokens", 0),
                "cache_write": usage.get("cache_creation_input_tokens", 0),
                "cache_write_1h": usage.get("cache_creation", {}).get("ephemeral_1h_input_tokens", 0),                
                "cache_read": usage.get("cache_read_input_tokens", 0),
                "output": usage.get("output_tokens", 0),
                "tools": tools,
                "calls": calls,                
            }

    return list(responses.values())


def parse_session(path):
    path = Path(path)
    rs = parse_transcript(path)
    for r in rs:
        r["source"] = "main"

    sub_dir = path.with_suffix("") / "subagents"
    for f in sorted(sub_dir.glob("agent-*.jsonl")):
        meta = f.with_suffix(".meta.json")
        agent_type = "subagent"
        if meta.exists():
            agent_type = json.loads(meta.read_text(encoding="utf-8")).get("agentType", "subagent")
        for r in parse_transcript(f):
            r["source"] = agent_type
            rs.append(r)
    return rs


if __name__ == "__main__":
    rs = parse_session(sys.argv[1])

    keys = ["input", "cache_write", "cache_read", "output"]
    by_source = defaultdict(lambda: {"n": 0, "tokens": 0, "usd": 0.0})
    usd_by_type = dict.fromkeys(keys, 0.0)
    unknown = Counter()

    for r in rs:
        s = by_source[r["source"]]
        s["n"] += 1
        s["tokens"] += sum(r[k] for k in keys)
        c = cost_breakdown(r)
        if c is None:
            unknown[r["model"]] += 1
            continue
        s["usd"] += sum(c.values())
        for k in keys:
            usd_by_type[k] += c[k]

    total_usd = sum(usd_by_type.values())
    print(tr("총 비용(API 환산)", "Total cost (API prices)") + f": ${total_usd:,.2f}")
    print(tr("토큰 종류별 비용:", "Cost by token type:"))
    for k in keys:
        print(f"  {k:12} ${usd_by_type[k]:>9,.2f}  ({usd_by_type[k] / total_usd:5.1%})")
    print(tr("출처별:", "By source:"))
    for name, s in sorted(by_source.items(), key=lambda x: -x[1]["usd"]):
        print(f"  {name:20} {tr('응답', 'responses')} {s['n']:>4}  {tr('토큰', 'tokens')} {s['tokens']:>13,}  ${s['usd']:>8,.2f}")
    if unknown:
        print(tr("가격표에 없는 모델(비용 제외):", "Models without a price (cost excluded):"), dict(unknown))