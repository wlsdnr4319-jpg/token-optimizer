"""맥락 크기별 비용과, 자동 압축을 더 일찍 했다면 줄었을 비용을 계산한다."""
import statistics

from pricing import PRICES, cost_breakdown

BAND = 100_000
TRIGGERS = (150_000, 200_000, 250_000, 300_000, 350_000)
WINDOW_MARGIN = 33_000      # autoCompactWindow 40만일 때 실제 압축은 약 36.7만에서 일어남 (기록 실측)
SUMMARY_OUTPUT = 5_000      # 압축 요약 출력 토큰(가정)
DEFAULT_POST = 100_000      # 압축 기록이 없을 때 압축 직후 맥락(가정)


def priced(tl):
    return [(r, cost_breakdown(r)) for r in tl if r["context"] and r["model"] in PRICES]


def cost_by_band(timelines):
    """{맥락 구간(10만 단위, 30만 이상은 3): [요청 수, 비용]}"""
    bands = {}
    for tl in timelines:
        for r, c in priced(tl):
            b = bands.setdefault(min(r["context"] // BAND, 3), [0, 0.0])
            b[0] += 1
            b[1] += sum(c.values())
    return bands


def shrank(prev, r):
    return prev is not None and r["context"] < prev * 0.7


def post_compaction(timelines):
    """압축 직후 맥락의 중앙값."""
    sizes = []
    for tl in timelines:
        prev = None
        for r, _ in priced(tl):
            if shrank(prev, r):
                sizes.append(r["context"])
            prev = r["context"]
    return statistics.median(sizes) if sizes else DEFAULT_POST


def savings(timelines, trigger, post):
    """맥락이 trigger 를 넘을 때 post 로 압축했다면 줄었을 비용(압축 비용을 뺀 값, 근사)."""
    total = 0.0
    for tl in timelines:
        prev, drop = None, 0      # drop: 앞당겨 압축해서 사라졌을 토큰
        for r, c in priced(tl):
            p = PRICES[r["model"]]
            if shrank(prev, r):
                drop = 0          # 실제로 압축된 지점부터는 다시 같아짐
            if r["context"] - drop > trigger:
                total -= ((r["context"] - drop) * p["cache_read"] + SUMMARY_OUTPUT * p["output"] + post * p["cw_1h"]) / 1e6
                drop = r["context"] - post
            expired = c["cache_write"] if r["gap_min"] >= 60 else 0
            total += drop / r["context"] * (c["cache_read"] + expired)
            prev = r["context"]
    return total


def recommend_window(timelines):
    """(추천 autoCompactWindow, 절약 추정). 효과가 비슷하면 압축이 적은 큰 값을 고른다."""
    post = post_compaction(timelines)
    result = {t: savings(timelines, t, post) for t in TRIGGERS if t > post * 1.2}
    if not result or max(result.values()) <= 0:
        return None, 0.0
    best = max(result.values())
    trigger = max(t for t, usd in result.items() if usd >= best * 0.9)
    return round((trigger + WINDOW_MARGIN) / 10_000) * 10_000, result[trigger]


if __name__ == "__main__":
    def fake(contexts):
        return [{"model": "claude-opus-5-5", "context": n, "gap_min": 0, "input": 0, "cache_write": 0,
                 "cache_write_1h": 0, "cache_read": n, "output": 0} for n in contexts]

    small, large = fake([60_000] * 50), fake(range(60_000, 360_000, 1_000))
    assert recommend_window([small]) == (None, 0.0)          # 맥락이 작으면 추천하지 않는다
    window, usd = recommend_window([large])
    assert window and 0 < usd < sum(c for _, c in cost_by_band([large]).values())
    assert post_compaction([fake([300_000, 90_000])]) == 90_000
    print("ok")
