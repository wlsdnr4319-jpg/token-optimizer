import statistics
import sys
from datetime import datetime, timezone

from diagnose import diagnose_all
from parse import CLAUDE_DIR


def usd(items):
    return sum(c for _, c in items)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("사용법: python compare.py 2026-12-22T14:00")
    # 기록의 시각은 UTC 라서 입력한 현지 시각을 UTC 로 바꿔 비교한다
    cut = datetime.fromisoformat(sys.argv[1]).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    root = CLAUDE_DIR / "projects"
    _, found_b, starts_b, used_b = diagnose_all(root, until=cut)
    _, found_a, starts_a, used_a = diagnose_all(root, since=cut)
    n_b, n_a = used_b["응답"], used_a["응답"]
    if not n_b or not n_a:
        sys.exit(f"비교할 응답이 없음: 전 {n_b}개, 후 {n_a}개")

    print(f"응답 수: 전 {n_b:,}  후 {n_a:,}   (아래는 응답 1,000개당)\n")
    print(f"{'횟수 전':>8} {'후':>7} {'비용 전':>9} {'후':>8}  패턴")
    for name in sorted(found_b.keys() | found_a.keys(), key=lambda k: -usd(found_b.get(k, [])))[:12]:
        b, a = found_b.get(name, []), found_a.get(name, [])
        print(f"{len(b) / n_b * 1000:>9.1f} {len(a) / n_a * 1000:>8.1f} "
              f"{usd(b) / n_b * 1000:>10.2f} {usd(a) / n_a * 1000:>9.2f}  {name}")

    for label, starts in (("전", starts_b), ("후", starts_a)):
        if starts:
            print(f"첫 응답 맥락 중앙값 {label}: {statistics.median(c for _, c, _ in starts):,.0f} (세션 {len(starts)}개)")