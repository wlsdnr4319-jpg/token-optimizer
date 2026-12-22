import sys
from datetime import datetime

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
        return "캐시 만료 (1시간 넘게 쉼)"
    if r["cache_read"] < r["cache_write"]:
        return "캐시 대부분 다시 씀 (모델·설정 변경, 압축 등)"
    return "새 내용 추가 (도구 결과·긴 입력)"


if __name__ == "__main__":
    tl = build_timeline(parse_session(sys.argv[1]))

    print(f"응답 {len(tl)}개, 맥락 크기: 시작 {tl[0]['context']:,} → 끝 {tl[-1]['context']:,} (최대 {max(r['context'] for r in tl):,})")
    total_cw = sum(r["cw_usd"] for r in tl)
    print(f"캐시 쓰기 비용 합계: ${total_cw:,.2f}")

    print("\n캐시 쓰기 비용 상위 10건:")
    top = sorted(tl, key=lambda r: -r["cw_usd"])[:10]
    for r in top:
        print(f"  {r['timestamp'][:16]}  ${r['cw_usd']:5.2f}  쓰기 {r['cache_write']:>8,}  맥락 {r['context']:>8,}"
              f"  쉰 시간 {r['gap_min']:6.1f}분  {guess_cause(r)}")
    print(f"  → 상위 10건이 캐시 쓰기 비용의 {sum(r['cw_usd'] for r in top) / total_cw:.0%}")