import sys
from collections import defaultdict
from pathlib import Path

from parse import parse_session
from pricing import PRICES
from timeline import build_timeline

BIG_OUTPUT = 10_000   # 도구 호출 한 번 뒤 맥락이 이만큼 넘게 늘면 표시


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


def diagnose_session(path, found):
    tl = build_timeline(parse_session(path))
    seen_files = set()
    for i, r in enumerate(tl):
        # A. 캐시 만료 후 재시작
        if r["gap_min"] >= 60 and r["cache_write"] > 20_000:
            found["캐시 만료 후 재시작"].append((path.name, r["cw_usd"]))

        if i + 1 >= len(tl) or not r["calls"]:
            continue
        added = tl[i + 1]["context"] - r["context"]
        if added <= 0:
            continue
        cost = lifetime_usd(tl, i + 1, added)

        # B. 한 번에 맥락이 크게 늘어남 (도구별로 나눔)
        if added >= BIG_OUTPUT:
            found[f"맥락 1만+ 증가: {r['calls'][0][0]}"].append((path.name, cost))

        # C. 같은 파일 다시 읽기
        for name, inp in r["calls"]:
            if name == "Read":
                f = inp.get("file_path", "").lower()
                if f in seen_files:
                    found["같은 파일 다시 읽기 (Read)"].append((path.name, cost / len(r["calls"])))
                seen_files.add(f)


def diagnose_all(root):
    found = defaultdict(list)
    sessions = sorted(root.glob("*/*.jsonl"))
    for path in sessions:
        diagnose_session(path, found)
    return sessions, found


if __name__ == "__main__":
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.home() / ".claude" / "projects"
    sessions, found = diagnose_all(root)

    print(f"세션 {len(sessions)}개 진단\n")
    print(f"{'낭비 패턴':28} {'횟수':>5} {'세션':>4} {'추정 비용':>10}")
    for name, items in sorted(found.items(), key=lambda x: -sum(c for _, c in x[1]))[:10]:
        usd = sum(c for _, c in items)
        n_sessions = len({s for s, _ in items})
        print(f"{name:28} {len(items):>5} {n_sessions:>4} ${usd:>9,.2f}")