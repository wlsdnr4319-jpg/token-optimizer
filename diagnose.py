import json
import re
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

from context import cost_by_band
from lang import tr
from parse import CLAUDE_DIR, parse_session
from pricing import PRICES
from timeline import build_timeline

BIG_OUTPUT = 10_000   # 도구 호출 한 번 뒤 맥락이 이만큼 넘게 늘면 표시
BLOCK_MARK = "UserPromptSubmit operation blocked by hook"   # 차단 시 기록에 남는 문구


def lifetime_usd(tl, i, added):
    """i번째 응답 뒤에 붙은 added 토큰이 세션이 끝날 때까지 드는 비용(근사)."""
    p = PRICES.get(tl[i]["model"])
    if p is None:
        return 0.0
    base = tl[i]["context"]
    later = 0
    for r in tl[i + 1:]:
        if r["context"] < base:      # 압축·/clear 로 맥락이 줄면 거기서 끝
            break
        later += 1
    return added * (p["cw_1h"] + p["cache_read"] * max(later - 1, 0)) / 1e6


def diagnose_session(path, tl, found, used, since="", until="9999"):
    seen_files = set()
    for i, r in enumerate(tl):
        if not since <= r["timestamp"] < until:
            for name, inp in r["calls"]:
                if name == "Read":
                    seen_files.add(inp.get("file_path", "").lower())
            continue
        used["응답"] += 1   # 전후 비교할 때 나누는 기준
        if r["model"] not in PRICES and r["context"]:   # 맥락 0 은 실제 호출이 아닌 <synthetic>
            used[f"가격 없음: {r['model']}"] += 1
        # A. 캐시 만료 후 재시작
        if r["gap_min"] >= 60 and r["cache_write"] > 20_000:
            found[tr("캐시 만료 후 재시작", "Restart after cache expiry")].append((path.name, r["cw_usd"]))
        # 도구별 호출 수 (확장 사용 여부 판단용). Skill·Agent 는 어떤 것을 불렀는지도 센다
        for name, inp in r["calls"]:
            used[name] += 1
            if name in ("Skill", "Agent"):
                used[f"{name}:{inp.get('skill') or inp.get('subagent_type')}"] += 1

        if i + 1 >= len(tl) or not r["calls"]:
            continue
        added = tl[i + 1]["context"] - r["context"]
        if added <= 0:
            continue
        cost = lifetime_usd(tl, i + 1, added)

        # B. 한 번에 맥락이 크게 늘어남 (도구별로 나눔)
        if added >= BIG_OUTPUT:
            found[tr("맥락 1만+ 증가: ", "Context +10k: ") + r["calls"][0][0]].append((path.name, cost))

        # C. 같은 파일 다시 읽기
        for name, inp in r["calls"]:
            if name == "Read":
                f = inp.get("file_path", "").lower()
                if f in seen_files:
                    found[tr("같은 파일 다시 읽기 (Read)", "Same file read again (Read)")].append((path.name, cost / len(r["calls"])))
                seen_files.add(f)
    # 첫 응답 맥락 = 일을 시작하기 전 고정 비용 (시스템 프롬프트·도구·MCP·스킬 목록·CLAUDE.md + 첫 메시지)
    return (tl[0]["timestamp"], tl[0]["context"], path.parent.name) if tl and since <= tl[0]["timestamp"] < until else None       

def find_blocks(path):
    """hook 차단마다 [안내된 재저장 비용, 차단 뒤 Claude 가 응답했는지(= 다시 보냄)]."""
    blocks = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip() or (not blocks and BLOCK_MARK not in line):
                continue   # 첫 차단 전 줄은 파싱하지 않음 (속도)
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            if r.get("type") == "system" and str(r.get("content", "")).startswith(BLOCK_MARK):
                m = re.search(r"\$([\d.]+)", r["content"])
                blocks.append([float(m.group(1)) if m else 0.0, False])
            elif blocks and r.get("type") == "assistant":
                blocks[-1][1] = True
    return blocks

def diagnose_all(root, since="", until="9999"):
    found = defaultdict(list)
    used = Counter()   # 도구 이름 → 호출 수
    starts = []   # 세션별 (첫 응답 시각, 첫 응답 맥락, 폴더)
    timelines = []   # 세션별 응답 목록 (기간과 상관없이 전체)
    sessions = sorted(root.glob("*/*.jsonl"))
    for path in sessions:
        tl = build_timeline(parse_session(path))
        timelines.append(tl)
        start = diagnose_session(path, tl, found, used, since, until)
        if start:
            starts.append(start)
    return sessions, found, starts, used, timelines


if __name__ == "__main__":
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else CLAUDE_DIR / "projects"
    sessions, found, starts, used, timelines = diagnose_all(root)
    if not starts:
        sys.exit(tr("분석할 대화 기록이 없음", "No transcripts to analyze") + f": {root}")

    bands = cost_by_band(timelines)
    total = sum(usd for _, usd in bands.values()) or 1   # 전부 가격 없는 모델이면 0 으로 나누지 않게
    print(tr(f"세션 {len(sessions)}개 진단, 메인 대화 총비용 약 ${total:,.2f} (API 가격 환산)\n",
             f"Diagnosed {len(sessions)} sessions, main conversations cost about ${total:,.2f} at API prices\n"))
    print(tr(f"{'낭비 패턴':28} {'횟수':>5} {'세션':>4} {'추정 비용':>10} {'전체 대비':>6}",
             f"{'Waste pattern':28} {'count':>5} {'sess':>4} {'est. cost':>10} {'share':>6}"))
    for name, items in sorted(found.items(), key=lambda x: -sum(c for _, c in x[1]))[:10]:
        usd = sum(c for _, c in items)
        n_sessions = len({s for s, _ in items})
        print(f"{name:28} {len(items):>5} {n_sessions:>4} ${usd:>9,.2f} {usd / total:>6.1%}")

    for key, n in used.items():
        if key.startswith("가격 없음"):
            model = key.split(": ", 1)[1]
            print(tr(f"※ {key} 응답 {n}개는 $0 으로 계산됨 → pricing.py 에 추가",
                     f"※ No price for {model}: {n} responses counted as $0 → add it to pricing.py"))

    print(tr("\n맥락 크기별 비용", "\nCost by context size"))
    for k, (n, usd) in sorted(bands.items()):
        size = f"{k * 100}k+" if k == 3 else f"{k * 100}-{k * 100 + 100}k"
        print(tr(f"  {size:>9}  요청 {n:>6,}  ${usd:>8,.2f} {usd / total:>6.1%}  요청당 ${usd / n:.3f}",
                 f"  {size:>9}  requests {n:>6,}  ${usd:>8,.2f} {usd / total:>6.1%}  ${usd / n:.3f} per request"))

    contexts = sorted(c for _, c, _ in starts)
    median = statistics.median(contexts)
    print(tr(f"\n세션 첫 응답 맥락 (고정 비용): 중앙값 {median:,.0f}  최소 {contexts[0]:,}  최대 {contexts[-1]:,}",
             f"\nFirst-turn context (fixed cost): median {median:,.0f}  min {contexts[0]:,}  max {contexts[-1]:,}"))
    for ts, ctx, folder in sorted(starts)[-10:]:
        print(f"  {ts[:16]}  {ctx:>7,}  {folder}")

    blocks = [b for path in sessions for b in find_blocks(path)]
    closed = [usd for usd, resent in blocks if not resent]
    print(tr(f"\nhook 차단 {len(blocks)}회: 다시 보냄 {len(blocks) - len(closed)}회, "
             f"닫음 {len(closed)}회 (피한 재저장 비용 약 ${sum(closed):.2f}, 새 세션 비용 빼기 전)",
             f"\nHook blocks: {len(blocks)} ({len(blocks) - len(closed)} resent, {len(closed)} left the session; "
             f"avoided about ${sum(closed):.2f} of cache rewrites, before new-session cost)"))