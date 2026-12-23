import locale
import os

# TOKEN_OPTIMIZER_LANG=ko|en 이 있으면 그 값, 없으면 시스템 언어. 한국어가 아니면 모두 영어
KOREAN = (os.environ.get("TOKEN_OPTIMIZER_LANG") or locale.getlocale()[0] or "").lower().startswith("ko")


def tr(ko, en):
    return ko if KOREAN else en
