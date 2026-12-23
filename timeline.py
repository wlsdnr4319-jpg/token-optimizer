import sys
from datetime import datetime

from lang import tr
from parse import parse_session
from pricing import cost_breakdown


def to_time(ts):
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def build_timeline(rs):
    main = sorted((r for r in rs if r["source"] == "main"), key=lambda r: r["timestamp"])
    prev = None
    for r in main:
        r["context"] = r["input"] + r["cache_write"] + r["cache_read"]
        r["gap_min"] = (to_time(r["timestamp"]) - to_time(prev["timestamp"])).total_seconds() / 60 if prev else 0
        r["prev_tools"] = prev["tools"] if prev else []
        c = cost_breakdown(r)
        r["cw_usd"] = c["cache_write"] if c else 0
        prev = r
    return main


def guess_cause(r):
    if r["gap_min"] >= 60:
        return tr("캐시 만료 (1시간 넘게 쉼)", "cache expired (idle for 1h+)")
    if r["cache_read"] < r["cache_write"]:
        return tr("캐시 대부분 다시 씀 (모델·설정 변경, 압축 등)", "most of the cache rewritten (model/settings change, compaction)")
    return tr("새 내용 추가 (도구 결과·긴 입력)", "new content (tool results, long input)")


if __name__ == "__main__":
    tl = build_timeline(parse_session(sys.argv[1]))

    first, last, peak = tl[0]["context"], tl[-1]["context"], max(r["context"] for r in tl)
    print(tr(f"응답 {len(tl)}개, 맥락 크기: 시작 {first:,} → 끝 {last:,} (최대 {peak:,})",
             f"{len(tl)} responses, context size: start {first:,} → end {last:,} (peak {peak:,})"))
    total_cw = sum(r["cw_usd"] for r in tl)
    print(tr("캐시 쓰기 비용 합계", "Total cache write cost") + f": ${total_cw:,.2f}")

    print(tr("\n캐시 쓰기 비용 상위 10건:", "\nTop 10 cache writes by cost:"))
    top = sorted(tl, key=lambda r: -r["cw_usd"])[:10]
    for r in top:
        print(f"  {r['timestamp'][:16]}  ${r['cw_usd']:5.2f}  {tr('쓰기', 'write')} {r['cache_write']:>8,}  {tr('맥락', 'context')} {r['context']:>8,}"
              f"  {tr('쉰 시간', 'idle')} {r['gap_min']:6.1f}{tr('분', ' min')}  {guess_cause(r)}")
    share = sum(r["cw_usd"] for r in top) / total_cw
    print(tr(f"  → 상위 10건이 캐시 쓰기 비용의 {share:.0%}", f"  → the top 10 are {share:.0%} of cache write cost"))