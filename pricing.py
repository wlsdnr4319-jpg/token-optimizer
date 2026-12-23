# 출처: https://platform.claude.com/docs/en/about-claude/pricing (2026-12-23 확인)
# 단위: 달러 / 100만 토큰
PRICES = {
    "claude-fable-5-2":  {"input": 8.00, "cw_5m": 10.00, "cw_1h": 16.00, "cache_read": 0.20, "output": 40.00},
    "claude-opus-5-5":   {"input": 4.00, "cw_5m": 5.00,  "cw_1h": 8.00,  "cache_read": 0.20, "output": 20.00},
    "claude-sonnet-5-5": {"input": 2.00, "cw_5m": 2.50,  "cw_1h": 4.00,  "cache_read": 0.10, "output": 10.00},
    "claude-sonnet-5-6": {"input": 2.00, "cw_5m": 2.50,  "cw_1h": 4.00,  "cache_read": 0.10, "output": 10.00},
    "claude-haiku-5-5":  {"input": 0.10, "cw_5m": 0.125, "cw_1h": 0.20,  "cache_read": 0.01, "output": 0.50},
    "claude-opus-4-8":   {"input": 5.00, "cw_5m": 6.25,  "cw_1h": 10.00, "cache_read": 0.50, "output": 25.00},
    "claude-opus-5-6":   {"input": 4.00, "cw_5m": 5.00,  "cw_1h": 8.00,  "cache_read": 0.20, "output": 20.00},
}
# Haiku 5.5 는 프롬프트(입력+캐시 쓰기+캐시 읽기)가 10만 토큰을 넘으면 비싼 가격
HAIKU_LONG = {"input": 0.50, "cw_5m": 0.625, "cw_1h": 1.00, "cache_read": 0.05, "output": 2.50}


def cost_breakdown(r):
    p = PRICES.get(r["model"])
    if p is None:
        return None
    if r["model"] == "claude-haiku-5-5" and r["input"] + r["cache_write"] + r["cache_read"] > 100_000:
        p = HAIKU_LONG
    cw_1h = r["cache_write_1h"]
    cw_5m = r["cache_write"] - cw_1h
    return {
        "input": r["input"] * p["input"] / 1e6,
        "cache_write": (cw_5m * p["cw_5m"] + cw_1h * p["cw_1h"]) / 1e6,
        "cache_read": r["cache_read"] * p["cache_read"] / 1e6,
        "output": r["output"] * p["output"] / 1e6,
    }