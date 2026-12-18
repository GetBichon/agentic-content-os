"""Brand-independent decisions. Callers provide local policy, state and I/O."""
from __future__ import annotations

import datetime as dt
import math
from pathlib import Path
import re
import statistics
import sys
from typing import Any


OPENER_STEM_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("拜託", re.compile(r"^[「『\"'【\[]*\s*拜託")),
    ("WAIT", re.compile(r"^[「『\"'【\[]*\s*wait\b", re.I)),
    ("STOP", re.compile(r"^[「『\"'【\[]*\s*stop\b", re.I)),
    ("QUIT", re.compile(r"^[「『\"'【\[]*\s*quit\b", re.I)),
    ("DON'T", re.compile(r"^[「『\"'【\[]*\s*don'?t\b", re.I)),
    ("NEVER", re.compile(r"^[「『\"'【\[]*\s*never\b", re.I)),
    ("先別", re.compile(r"^[「『\"'【\[]*\s*先別")),
    ("千萬別", re.compile(r"^[「『\"'【\[]*\s*千萬別")),
    ("別再", re.compile(r"^[「『\"'【\[]*\s*別再")),
    ("不要再", re.compile(r"^[「『\"'【\[]*\s*不要再")),
    ("HARD_TRUTH", re.compile(r"^[「『\"'【\[]*\s*(?:hard\s+truth|unpopular\s+opinion|實話|老實[講說])", re.I)),
    ("WHY", re.compile(r"^[「『\"'【\[]*\s*(?:why\b|為什麼)", re.I)),
    ("STILL", re.compile(r"^[「『\"'【\[]*\s*(?:still\b|(?:你)?還在)", re.I)),
)

HOOK_FAMILY_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    # Explicit leading contrarian openers win even when the line also contains numbers.
    (
        "contrarian_truth",
        re.compile(
            r"^[「『\"“'【\[]*\s*(?:"
            r"沒人(?:敢)?(?:告訴你|說|講|教)|(?:nobody|no\s+one)\s+(?:ever\s+)?(?:tells|told|talks|says|mentions)"
            r"|hard\s+truth|unpopular\s+opinion|老實[講說]|說實話|實話|為什麼|why\b"
            r"|你(?:根本)?不需要|you\s+(?:do\s+not|don'?t)\s+need\b"
            r"|你(?:把)?.{0,10}(?:做反|寫反|用錯|做錯)了|you'?(?:re|\s+are)\s+doing\b.{0,24}\bwrong\b"
            r"|(?:我在|待了|做了)\s*\d+\s*\+?\s*年|i\s+(?:spent|worked|ran)\b.{0,24}\b\d+\s*\+?\s*years?\b"
            r"|[「『\"“][^」』\"”？?]{3,50}[」』\"”][，,.。]?\s*(?:好|行|沒關係|fine\b|ok\b|okay\b)"
            r"|(?:\.\.\.|…|……)|就在那(?:一刻|個時候)"
            r")",
            re.I,
        ),
    ),
    (
        "news_shock",
        re.compile(
            r"居然|竟然|突襲|凌晨|剛(?:剛|實測|公開|上線|開放)|正式(?:開放|上線)|免候補"
            r"|看我把.{1,20}(?:丟進|貼進|放進)|新(?:改版|規則|功能).{0,16}(?:上線|生效|開放|改了)"
            r"|就要改了|即將(?:改|關閉|生效)"
            r"|just\s+(?:dropped|launched|released|published|shipped|opened)|actually\s+published|\bovernight\b"
            r"|^\s*watch\s+(?:what|this|me)\b|^\s*(?:this|these)\s+(?:is|are)\s+(?:the\s+)?new\b"
            r"|\bchanges?\s+on\b|\bbefore\s+(?:you|it|they|the)\b.{0,24}\b(?:change|changes|end|ends|close|closes|expires)\b",
            re.I,
        ),
    ),
    (
        "proof_number",
        re.compile(
            r"實測|拆解|真實(?:帳單|後台|數字|數據|截圖)|公開|從\s*\d+"
            r"|賠掉|虧掉|虧了.{0,12}\d|白花.{0,12}\d|少賺.{0,12}\d"
            r"|以前.{1,18}(?:現在|如今).{0,10}(?:只要|只花|剩|\d+)"
            r"|(?:換掉|取代).{0,18}(?:每月|原本|外包)"
            r"|連(?:續|發|跑|做)\s*(?:\d+|\{[^}]+\})\s*(?:天|週|個月|支|篇)|(?:我|我們)的?前\s*(?:\d+|\{[^}]+\})\s*(?:支|篇|次|個)"
            r"|直接拿去抄|拿去直接用|這\s*\d+\s*(?:行|步|招|個).{0,12}(?:抄|直接用|拿走)"
            r"|同時跑了\s*\d+|有\s*\d[\d,.]*\s?%|^\s*\d[\d,.]*\s?%"
            r"|(?:we\s+|i\s+)?(?:tested|audited)\s+\d+|real\s+numbers|breakdown|\d+x\s+(?:more|higher|shares|views)"
            r"|\$\s?\d[\d,]*(?:\.\d+)?\s+(?:is|was)\s+what\b|\bcost\s+(?:me|us)\b|\blost\s+\$\s?\d"
            r"|\bused\s+to\s+take\b|\bnow\s+(?:it\s+)?(?:only\s+)?takes?\b"
            r"|\breplaced?\b.{0,30}\$\s?\d|\$\s?\d.{0,30}\breplaced?\b|\binstead\s+of\s+(?:paying|hiring)\b"
            r"|\bi\s+\w+(?:ed)?\s+.{0,25}\bfor\s+\d+\s+(?:days?|weeks?|months?)\b|\bmy\s+first\s+\d+\b"
            r"|^\s*steal\b|\bsteal\s+(?:this|these|my)\b|\b(?:vs\.?|versus)\b|\b\d[\d,.]*\s?%\s+of\b"
            r"|\bthis\s+was\b.{0,30}\bthis\s+is\b",
            re.I,
        ),
    ),
    (
        "pain_question",
        re.compile(
            r"(?:^(?:are\s+you\s+)?still\b|(?:你)?還在|每天花|是不是還在|still\s+\w+ing).{0,100}[？?]"
            r"|^\s*如果你|^\s*if\s+(?:you|your)\b"
            r"|^\s*[「『\"“][^」』\"”]{3,50}[？?][」』\"”]"
            r"|^(?:月薪|收費|接案|粉絲|客單價|預算).{1,14}[：:,，]"
            r"|^\s*[A-Za-z][\w ]{2,28}(?:ers|ists|ors|ants)\b[^.!?\n]{0,20}:",
            re.I,
        ),
    ),
    (
        "contrarian_truth",
        re.compile(
            r"實話|老實[講說]|真相|不是.{1,16}[，,、]|打臉|九成|十次有九次|為什麼|而且不怪你|其實剛好相反|越.{1,8}反而越"
            r"|hard\s+truth|unpopular|myth|wrong\s+way|^why\b|9\s+out\s+of\s+10"
            r"|most\s+(?:people|creators|teams)\s+(?:get|think|waste)"
            r"|\b(?:nobody|no\s+one)\s+(?:ever\s+)?(?:tells|told|talks|says|mentions)\b"
            r"|\byou\s+(?:do\s+not|don'?t)\s+need\b",
            re.I,
        ),
    ),
    ("pain_question", re.compile(r"[？?]\s*$")),
    ("imperative_stop", re.compile(r"^(?:[「『\"'【\[]*\s*)?(?:拜託|先別|千萬別|別再|不要再|停止|wait\b|stop\b|quit\b|don'?t\b|never\b)", re.I)),
)


def extract_opener_stem(first_line: str) -> str | None:
    """Return normalized leading opener stem if Line 1 uses a recurring formulaic prefix."""
    s = (first_line or "").strip()
    if not s:
        return None
    for stem, pat in OPENER_STEM_PATTERNS:
        if pat.search(s):
            return stem
    prefix = re.match(r"[a-zA-Z]+|[一-鿿]{1,3}", s)
    return (prefix[0] if prefix else s[:4]).casefold()


def classify_hook_family(first_line: str) -> str:
    """Classify Line 1 into one of 5 context-matched hook families (or 'other')."""
    s = (first_line or "").strip()
    if not s:
        return "other"
    stem = extract_opener_stem(s)
    if stem in ("拜託", "WAIT", "STOP", "QUIT", "DON'T", "NEVER", "先別", "千萬別", "別再", "不要再"):
        return "imperative_stop"
    for family, pat in HOOK_FAMILY_PATTERNS:
        if pat.search(s):
            return family
    return "other"


# ── Bilingual 5-Check Hook Scorer (modeled on hookscore.py: LENGTH, SPECIFICITY, STAKES, FRONTLOAD, ADDRESS) ──

_HOOK_WORD_RE = re.compile(r"[A-Za-z0-9$%'’-]+")
_HOOK_NUMBER_RE = re.compile(
    r"(?:NT)?\$\s?\d[\d,]*(?:\.\d+)?"
    r"|\b\d[\d,]*(?:\.\d+)?\s?(?:%|k\b|m\b|x\b|hrs?\b|hours?\b|mins?\b|minutes?\b|secs?\b|seconds?\b|days?\b|weeks?\b|months?\b|years?\b)?"
    r"|\d[\d,]*(?:\.\d+)?\s*(?:萬|億|千|百|元|塊|小時|分鐘|分|秒|天|週|個月|年|倍|成|支|篇|步|行|張|組|次|人|家|款|%|x)",
    re.I,
)
_HOOK_PROPER_RE = re.compile(r"(?<!^)\b[A-Z][a-z]{2,}\b|\b(?:IG|Reels|Threads|YouTube|Shorts|Meta|ChatGPT|Claude|Notion|Figma|Stripe|Shopify|LINE|GA4|Canva|GitHub|API|DM|UTM|SEO|KPI|ROI|n8n)\b")
_HOOK_HASHTAG_RE = re.compile(r"(?:^|\s)#\w+")
_HOOK_EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]")
_HOOK_PUNCT_RE = re.compile(r"[\s，,。\.！？!?、：:；;「」『』\"'“”‘’（）()【】\[\]—–\-…·]+")

_HOOK_SPOKEN_NUMBERS_EN = frozenset({
    "zero", "two", "three", "four", "five", "six", "seven", "eight", "nine",
    "ten", "eleven", "twelve", "fifteen", "twenty", "thirty", "forty", "fifty",
    "sixty", "seventy", "eighty", "ninety", "hundred", "thousand", "million",
    "billion", "dozen", "half", "twice", "triple",
})
_HOOK_MONEY_WORDS_EN = frozenset({
    "dollars", "dollar", "bucks", "grand", "percent", "cents",
    "millionaire", "billionaire", "revenue", "profit", "salary", "rent",
})
_HOOK_STAKES_EN = frozenset({
    "stop", "never", "wrong", "mistake", "mistakes", "lost", "lose", "losing",
    "cost", "costs", "broke", "broken", "failed", "failure", "fail", "flop", "flops",
    "nobody", "no", "not", "don't", "dont", "doesn't", "didn't", "can't", "won't",
    "quit", "quitting", "fired", "deleted", "delete", "killed", "kills", "kill", "killers",
    "replaced", "replaces", "replacing", "cut", "beat", "free", "paid", "charged", "hired",
    "saved", "banned", "ban", "bans", "illegal", "worst", "hate", "hated", "wasted", "waste",
    "wasting", "scam", "lie", "lied", "lying", "truth", "secret", "hidden", "hiding",
    "stole", "stolen", "steal", "before", "until", "instead", "but", "except", "unless",
    "problem", "risk", "danger", "warning", "regret", "wish", "should", "shouldn't",
    "still", "already", "only", "without", "versus", "vs", "actually", "died", "tanked",
    "stalled", "burned", "burning", "audited", "tested", "lifted", "doubled", "trap",
    "paywall", "paywalls", "avoid", "avoiding", "ignoring", "ignored", "missing", "refund",
    "dropped", "launched", "shipped", "released", "published", "leaked", "overnight",
    "changed", "changes", "breaking",
})
_HOOK_WEAK_OPENERS_EN = (
    "so", "ok", "okay", "hey", "hi", "hello", "guys", "yo", "alright",
    "welcome", "today", "basically", "honestly", "look", "listen", "um",
    "just", "let", "lets", "let's", "i wanted", "i want", "one of",
    "have you", "did you", "do you", "are you", "in this", "in today",
    "the thing", "a lot", "there is", "there are", "this is", "it is",
    "as a", "when it", "if you've", "you know",
)
_HOOK_IMPERATIVES_EN = frozenset({
    "stop", "steal", "copy", "delete", "try", "watch", "read", "save",
    "use", "build", "make", "write", "send", "take", "start", "quit",
    "never", "always", "don't", "dont", "do", "put", "run", "check", "fix",
})

_HOOK_CONCRETE_ZH_RE = re.compile(
    r"月薪|年薪|月費|年費|月付|年繳|帳單|營收|利潤|客單價|轉換率|點擊率|留存率|完播率"
    r"|後台|截圖|條款|提案|外包|免費版|試用|退費|退款|私訊|留言|追蹤|觀看|觸及|粉絲|演算法"
    r"|腳本|清單|範本|報價單|合約|權限|欄位|API|按鈕|封面|字幕"
)
_HOOK_STAKES_ZH_RE = re.compile(
    r"賠掉|賠了|虧掉|虧了|浪費|白花|白做|燒掉|踩坑|踩雷|出包|涼掉|沒人|根本不|不需要"
    r"|錯了|做反|寫反|用錯|做錯|漏寫|漏掉|少做|換掉|砍掉|刪掉|封鎖|限流|降觸及|暴跌|歸零"
    r"|被摺|沒追蹤|沒成交|沒單|沒反應|沒人看|沒人回|打臉|真相|實話|不敢說|其實|反而|卻|但是"
    r"|差別|差距|差在哪|對決|以前|現在|別再|先別|千萬別|不要再|只有|只剩|不到|超過|免費|外包|月付"
    r"|退費|退款|拒買|不想|討厭|崩潰|受夠|撐不住|卡住|卡關|重做|等了|拿去抄|直接解|直接|不怪你"
    r"|不露臉|改了|就要改|失效|放棄|少一半|翻倍|多付|競品|拆出|爆文"
    r"|居然|竟然|突襲|凌晨|正式開放|免候補|剛上線|剛公開|剛開放|爆紅|破百|破萬|暴增|懷疑人生"
    r"|還在|手動|難聽|洗亂|九成|地雷"
)
_HOOK_WEAK_OPENERS_ZH = (
    "大家好", "哈囉", "嗨各位", "嗨大家", "今天想", "今天來", "今天要", "今天我們",
    "我們來", "最近很多人", "很多人問", "不知道你有沒有", "其實我覺得", "在開始之前",
    "在這支影片", "這支影片要", "這篇想", "跟大家分享", "想跟大家", "簡單來說",
    "基本上", "先跟大家", "先停一下", "建議先", "建議可以先", "身為一個",
)
_HOOK_IMPERATIVE_ZH_RE = re.compile(r"^[「『\"'【\[]*\s*(?:別再|先別|千萬別|不要再|看我|直接|拿去|快改|停|換掉|刪掉)")
_HOOK_DIRECT_CALLOUT_ZH_RE = re.compile(r"^(?:月薪|收費|接案|粉絲|客單價|預算|做|開|賣|寫).{1,14}[：:]")
_HOOK_IMPLIED_FIRST_PERSON_ZH_RE = re.compile(
    r"以前.{1,16}現在|實測|親測|踩坑|踩雷|漏寫|連發|連跑|換掉.{0,10}外包|花了我|拿去抄"
    r"|居然|竟然|突襲|凌晨|正式開放|免候補|？！|懷疑人生|實話|老實[講說]|說實話"
)

_HOOK_DEALBREAKERS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(?i)^\s*(?:stop scrolling|don'?t scroll)|^\s*(?:別再滑了|不要再滑了|先別滑走)"),
     'Opens with "stop scrolling" / "別再滑了". Asking for attention proves you have not earned it.'),
    (re.compile(r"(?i)\b(?:in (?:this|today'?s) (?:video|reel)|i'?m going to show you|i'?ll show you how)\b|在這支影片|今天這支影片|今天要來教大家"),
     "Video preamble. Delete it and open on the payoff."),
    (re.compile(r"(?i)^\s*(?:hey |hi |what'?s up |welcome )|^\s*(?:大家好|哈囉大家|嗨各位|歡迎回到)"),
     "Greeting. Nobody came to the feed to be greeted."),
    (_HOOK_HASHTAG_RE, "Hashtag in the hook. Move tags to the bottom of the caption."),
    (_HOOK_EMOJI_RE, "Emoji in the hook. Keep Line 1 / Frame 0 clean words."),
)
_HOOK_CHECKS = ("LENGTH", "SPECIFICITY", "STAKES", "FRONTLOAD", "ADDRESS")


def _clamp100(value: float) -> float:
    return max(0.0, min(100.0, value))


def _hook_lang(text: str) -> str:
    cjk = sum(1 for ch in text if "\u4e00" <= ch <= "\u9fff")
    non_space = sum(1 for ch in text if not ch.isspace())
    return "zh" if non_space > 0 and (cjk / non_space) >= 0.20 else "en"


def _en_words(text: str) -> list[str]:
    return _HOOK_WORD_RE.findall(re.sub(r"(?<=\d),(?=\d)", "", text))


def _check_hook_length(text: str, lang: str, platform: str) -> tuple[float, str]:
    stripped = text.strip()
    is_feed = platform == "threads"
    if lang == "zh":
        eff = len(_HOOK_PUNCT_RE.sub("", stripped))
        secs = eff / 5.0
        lo, hi = (8, 45) if is_feed else (8, 28)
        if lo <= eff <= hi:
            score = 100.0
        elif eff < lo:
            score = _clamp100(100.0 - (lo - eff) * 15.0)
        else:
            score = _clamp100(100.0 - (eff - hi) * 5.0)
        if not is_feed and len(stripped) > 38:
            score -= 12.0
        return _clamp100(score), f"{eff} chars, ~{secs:.1f}s spoken (want {lo}-{hi} chars)"
    w = _en_words(stripped)
    n = len(w)
    secs = n / 2.75
    lo, hi = (5, 22) if is_feed else (5, 12)
    if lo <= n <= hi:
        score = 100.0
    elif n < lo:
        score = _clamp100(100.0 - (lo - n) * 20.0)
    else:
        score = _clamp100(100.0 - (n - hi) * 11.0)
    if not is_feed and len(stripped) > 60:
        score -= 12.0
    return _clamp100(score), f"{n} words, {len(stripped)} chars, ~{secs:.1f}s spoken (want {lo}-{hi} words)"


def _check_hook_specificity(text: str, lang: str) -> tuple[float, str]:
    nums = [m.strip() for m in _HOOK_NUMBER_RE.findall(text) if m.strip()]
    propers = list(dict.fromkeys(_HOOK_PROPER_RE.findall(text)))
    extra: list[str] = []
    if lang == "zh":
        extra = list(dict.fromkeys(_HOOK_CONCRETE_ZH_RE.findall(text)))
    else:
        low = [w.lower().strip("'’") for w in _en_words(text)]
        extra = [w for w in low if w in _HOOK_SPOKEN_NUMBERS_EN or w in _HOOK_MONEY_WORDS_EN]
    hits = len(nums) + len(propers) + len(extra)
    score = 15.0 if hits == 0 else _clamp100(45.0 + hits * 30.0)
    found = ", ".join(nums[:2] + propers[:2] + extra[:2])
    detail = f"{hits} concrete marker(s): {found}" if found else "0 concrete markers - no number, price, or named artifact"
    return score, detail


def _check_hook_stakes(text: str, lang: str) -> tuple[float, str]:
    markers: list[str] = []
    if lang == "zh":
        markers.extend(dict.fromkeys(_HOOK_STAKES_ZH_RE.findall(text)))
    low_words = [w.lower().strip("'’") for w in _en_words(text)]
    markers.extend(sorted({w for w in low_words if w in _HOOK_STAKES_EN}))
    if re.search(r"(?:NT)?\$\s?\d|\d+\s*(?:萬|元|塊)", text):
        markers.append("price")
    if lang == "en" and re.search(r"\bused\s+to\b.*\bnow\b", text, re.I):
        markers.append("time_contrast")
    markers = list(dict.fromkeys(markers))
    n = len(markers)
    score = 20.0 if n == 0 else (70.0 if n == 1 else 100.0)
    detail = f"{n} tension marker(s): {', '.join(markers[:4])}" if markers else "0 tension markers - nothing is at stake"
    return score, detail


def _check_hook_frontload(text: str, lang: str) -> tuple[float, str]:
    stripped = text.strip()
    if not stripped:
        return 0.0, "empty"
    penalty = 0.0
    hit_opener = None
    if lang == "zh":
        for weak in _HOOK_WEAK_OPENERS_ZH:
            if stripped.startswith(weak):
                penalty, hit_opener = 30.0, weak
                break
        positions = [
            m.start()
            for pat in (_HOOK_STAKES_ZH_RE, _HOOK_NUMBER_RE, _HOOK_PROPER_RE, _HOOK_CONCRETE_ZH_RE)
            for m in (pat.search(stripped),)
            if m
        ]
        if not positions:
            base, where = 30.0, "no payload word anywhere in the line"
        else:
            pos = min(positions)
            if pos <= 8:
                base, where = 100.0, f"payload at char {pos + 1}"
            elif pos <= 16:
                base, where = 70.0, f"payload at char {pos + 1}, could move forward"
            else:
                base, where = 40.0, f"payload at char {pos + 1}, too late"
        detail = where + (f'; weak opener "{hit_opener}"' if hit_opener else "")
        return _clamp100(base - penalty), detail

    w = _en_words(stripped)
    if not w:
        return 0.0, "empty"
    low = [x.lower().strip("'’") for x in w]
    opener = " ".join(low[:2])
    for weak in _HOOK_WEAK_OPENERS_EN:
        if opener.startswith(weak) or low[0] == weak:
            penalty, hit_opener = 30.0, weak
            break
    payload = None
    for i, token in enumerate(low):
        if (
            token in _HOOK_STAKES_EN
            or token in _HOOK_SPOKEN_NUMBERS_EN
            or token in _HOOK_MONEY_WORDS_EN
            or _HOOK_NUMBER_RE.match(w[i])
            or (i > 0 and _HOOK_PROPER_RE.match(w[i]))
        ):
            payload = i
            break
    if payload is None:
        base, where = 30.0, "no payload word anywhere in the line"
    elif payload <= 3:
        base, where = 100.0, f"payload at word {payload + 1}"
    elif payload <= 6:
        base, where = 70.0, f"payload at word {payload + 1}, could move forward"
    else:
        base, where = 40.0, f"payload at word {payload + 1}, too late"
    detail = where + (f'; weak opener "{hit_opener}"' if hit_opener else "")
    return _clamp100(base - penalty), detail


def _check_hook_address(text: str, lang: str) -> tuple[float, str]:
    stripped = text.strip()
    if lang == "zh":
        if "你" in stripped or _HOOK_DIRECT_CALLOUT_ZH_RE.search(stripped):
            return 100.0, "speaks directly to the viewer"
        if _HOOK_IMPERATIVE_ZH_RE.search(stripped):
            return 90.0, "direct imperative opener"
        if "我" in stripped or _HOOK_IMPLIED_FIRST_PERSON_ZH_RE.search(stripped):
            return 75.0, "first-person or lived receipt"
        return 35.0, "abstract third person, nobody in the room"
    low = stripped.lower()
    w = [x.lower().strip("'’") for x in _en_words(stripped)]
    if re.search(r"\b(?:you|your|you're|youre|yourself)\b", low):
        return 100.0, "speaks to the viewer"
    if w and w[0] in _HOOK_IMPERATIVES_EN:
        return 90.0, f'imperative opener ("{w[0]}")'
    if re.search(r"\b(?:i|my|me|we|our)\b", low):
        return 70.0, "first person, no viewer named"
    return 35.0, "third person, nobody in the room"


def score_hook(text: str, *, platform: str = "ig_reel") -> dict[str, Any]:
    """Score one opening hook line across 5 properties with bottleneck weighting (0-100).

    Local heuristic filter (not a view predictor): catches greetings, preambles,
    vague statements without numbers or stakes, slow frontloads, and essay-length hooks.
    """
    line = (text or "").strip()
    lang = _hook_lang(line)
    results = {
        "LENGTH": _check_hook_length(line, lang, platform),
        "SPECIFICITY": _check_hook_specificity(line, lang),
        "STAKES": _check_hook_stakes(line, lang),
        "FRONTLOAD": _check_hook_frontload(line, lang),
        "ADDRESS": _check_hook_address(line, lang),
    }
    flags = [msg for pat, msg in _HOOK_DEALBREAKERS if pat.search(line)]
    scores = [results[c][0] for c in _HOOK_CHECKS]
    overall = _clamp100(statistics.mean(scores) * 0.6 + min(scores) * 0.4 - len(flags) * 15.0)
    verdict = "STRONG" if overall >= 70.0 and min(scores) >= 55.0 and not flags else (
        "OK" if overall >= 50.0 else "WEAK"
    )
    weakest = min(_HOOK_CHECKS, key=lambda c: results[c][0])
    return {
        "hook": line,
        "lang": lang,
        "platform": platform,
        "hookFamily": classify_hook_family(line),
        "openerStem": extract_opener_stem(line),
        "checks": {k: {"score": round(v[0], 1), "detail": v[1]} for k, v in results.items()},
        "weakest": weakest,
        "flags": flags,
        "score": round(overall, 1),
        "verdict": verdict,
    }


def rank_hooks(lines: list[str], *, platform: str = "ig_reel") -> list[dict[str, Any]]:
    """Score and rank candidate hook lines highest-first."""
    scored = [score_hook(line, platform=platform) for line in lines if (line or "").strip()]
    return sorted(scored, key=lambda item: -item["score"])


def is_in_cooldown(arm: dict[str, Any], as_of: dt.date) -> bool:
    cooldown = arm.get("cooldownUntil")
    if not cooldown:
        return False
    try:
        return dt.date.fromisoformat(cooldown) > as_of
    except ValueError:
        return False


def score_arm(
    arm: dict[str, Any],
    total_dim_trials: int,
    ucb_weight: float,
    as_of: dt.date,
) -> dict[str, Any]:
    """Compute Exploit (posterior mean) & Explore (UCB) scores for one arm."""
    trials = max(0, int(arm.get("trials", 0)))
    wins = max(0, int(arm.get("wins", 0)))
    iterates = max(0, int(arm.get("iterates", 0)))
    kills = max(0, int(arm.get("kills", 0)))
    reward_sum = float(arm.get("rewardSum", 0.0))

    # Beta(1, 1) uniform prior on effective win rate; iterates count as 0.4 partial credit.
    alpha = 1.0 + wins + 0.4 * iterates
    beta = 1.0 + kills + 0.6 * iterates
    win_rate_mean = alpha / (alpha + beta)

    # Reward-per-trial signal (normalized gently into [0, 1] via 1 - exp(-x/6)).
    avg_reward = reward_sum / trials if trials > 0 else 0.0
    reward_signal = 1.0 - math.exp(-avg_reward / 6.0) if avg_reward > 0 else 0.0

    exploit_score = 0.55 * win_rate_mean + 0.45 * reward_signal

    # UCB exploration bonus: highest when trials == 0, shrinks as evidence accumulates.
    effective_total = max(2, total_dim_trials + 1)
    explore_bonus = ucb_weight * math.sqrt(math.log(effective_total) / (trials + 1.0))

    in_cooldown = is_in_cooldown(arm, as_of)
    fatigued = arm.get("status") == "FATIGUED"
    if in_cooldown:
        exploit_score *= 0.1
        explore_bonus *= 0.1
    elif fatigued:
        exploit_score *= 0.85

    return {
        "exploit": round(exploit_score, 3),
        "explore": round(exploit_score + explore_bonus, 3),
        "winRateMean": round(win_rate_mean, 3),
        "trials": trials,
        "status": arm.get("status", "EXPLORE"),
        "inCooldown": in_cooldown,
    }


def get_breaker_config(state: dict[str, Any]) -> dict[str, int]:
    raw = state.get("policyConfig", {}).get("circuitBreaker", {})
    return {
        "consecutiveZeroEngagementPosts": int(raw.get("consecutiveZeroEngagementPosts", 3)),
        "zeroGrowthDays": int(raw.get("zeroGrowthDays", 5)),
        "pauseHeavyProductionHours": int(raw.get("pauseHeavyProductionHours", 48)),
        "earlyWarnMinViews": int(raw.get("earlyWarnMinViews", 80)),
    }


def is_breaker_active(state: dict[str, Any]) -> bool:
    return state.get("circuitBreaker", {}).get("status") == "TRIPPED"


def run_breaker(
    storage,
    zero_engagement_streak: int | None,
    zero_growth_days: int | None,
    reset: bool,
    reason: str | None,
    state_path: Path,
    history_path: Path,
    now: dt.datetime | None = None,
    *, evidence: dict | None = None,
) -> int:
    ref = now or dt.datetime.now(dt.timezone.utc)
    if ref.tzinfo is None:
        ref = ref.replace(tzinfo=dt.timezone.utc)
    if reason:
        storage.check_zero_pii(reason, "circuit breaker reason")

    state = storage.load_state(state_path)
    cfg = get_breaker_config(state)
    cb = state.setdefault(
        "circuitBreaker",
        {
            "status": "ARMED",
            "trippedAt": None,
            "resumeHeavyAfter": None,
            "reason": None,
            "consecutiveZeroEngagement": 0,
            "consecutiveZeroGrowthDays": 0,
        },
    )

    if not reset and zero_engagement_streak is None and zero_growth_days is None:
        print(f"CIRCUIT BREAKER {cb['status']} (resumeHeavyAfter={cb.get('resumeHeavyAfter')})")
        return 0

    if evidence is None and zero_engagement_streak is not None and zero_engagement_streak > 0:
        print("Use feedback.py breaker with verified post snapshots instead of a raw streak.", file=sys.stderr)
        return 1

    if reset:
        if not is_breaker_active(state):
            return 0
        if not reason or ref < dt.datetime.fromisoformat(cb["resumeHeavyAfter"]):
            print("Wait for the full pause and supply --reason with confirmed probe recovery.", file=sys.stderr)
            return 1
        cb["status"] = "ARMED"
        cb["lastResetAt"] = ref.isoformat(timespec="seconds")
        cb["trippedAt"] = None
        cb["resumeHeavyAfter"] = None
        cb["reason"] = reason or "Reset after lightweight probe earned real engagement"
        cb["consecutiveZeroEngagement"] = 0
        cb["consecutiveZeroGrowthDays"] = (zero_growth_days if zero_growth_days is not None
                                           else cb.get("consecutiveZeroGrowthDays", 0))
        state["updatedAt"] = storage.today_iso(ref.date())
        storage.save_state(state, state_path)
        storage.append_history(
            {
                "timestamp": ref.isoformat(),
                "action": "circuit_breaker_reset",
                "reason": cb["reason"],
            },
            history_path=history_path,
        )
        print(f"CIRCUIT BREAKER ARMED: {cb['reason']}")
        return 0

    ze = int(zero_engagement_streak) if zero_engagement_streak is not None else int(cb.get("consecutiveZeroEngagement", 0))
    zg = int(zero_growth_days) if zero_growth_days is not None else int(cb.get("consecutiveZeroGrowthDays", 0))
    cb["consecutiveZeroEngagement"] = max(0, ze)
    cb["consecutiveZeroGrowthDays"] = max(0, zg)

    triggers: list[str] = []
    if evidence is not None and ze >= cfg["consecutiveZeroEngagementPosts"]:
        triggers.append(f"{ze} consecutive zero-engagement posts (limit={cfg['consecutiveZeroEngagementPosts']})")
    if zero_growth_days is not None and zg >= cfg["zeroGrowthDays"]:
        triggers.append(f"{zg} consecutive zero-growth days (limit={cfg['zeroGrowthDays']})")

    if triggers and not is_breaker_active(state):
        pause_hrs = cfg["pauseHeavyProductionHours"]
        resume_after = (ref + dt.timedelta(hours=pause_hrs)).isoformat(timespec="seconds")
        trip_reason = reason or "; ".join(triggers)
        cb["status"] = "TRIPPED"
        cb["trippedAt"] = ref.isoformat(timespec="seconds")
        cb["resumeHeavyAfter"] = resume_after
        cb["reason"] = trip_reason
        state["updatedAt"] = storage.today_iso(ref.date())
        storage.save_state(state, state_path)
        storage.append_history(
            {
                "timestamp": ref.isoformat(),
                "action": "circuit_breaker_tripped",
                "observations": evidence["recent"] if evidence else [],
                "consecutiveZeroEngagement": ze,
                "consecutiveZeroGrowthDays": zg,
                "resumeHeavyAfter": resume_after,
                "reason": trip_reason,
            },
            history_path=history_path,
        )
        print(
            f"[CIRCUIT BREAKER TRIPPED] {trip_reason}. "
            f"Pause heavy carousels/videos until {resume_after}; switch to lightweight rapid A/B probes."
        )
        return 0

    state["updatedAt"] = storage.today_iso(ref.date())
    storage.save_state(state, state_path)
    print(
        f"CIRCUIT BREAKER {cb['status']} "
        f"(zero_engagement_streak={ze}/{cfg['consecutiveZeroEngagementPosts']}, "
        f"zero_growth_days={zg}/{cfg['zeroGrowthDays']})"
    )
    return 0


def update_arm(arm, previous, effective_verdict, reward, activations, conversions,
               fatigue_limit, cooldown_until):
    """Apply one graded observation after the replay guard."""
    if previous == "INCONCLUSIVE":
        arm["starved"] = max(0, int(arm.get("starved", 0)) - 1)
    if effective_verdict == "INCONCLUSIVE":
        arm["starved"] = int(arm.get("starved", 0)) + 1
        return

    arm["trials"] = int(arm.get("trials", 0)) + 1
    arm["rewardSum"] = round(float(arm.get("rewardSum", 0.0)) + reward, 3)

    if effective_verdict == "WON":
        arm["wins"] = int(arm.get("wins", 0)) + 1
        arm["consecutiveDeclines"] = 0
        arm["cooldownUntil"] = None
        if arm["wins"] >= 2 or conversions >= 1:
            arm["status"] = "PROVEN"
    elif effective_verdict == "ITERATE":
        arm["iterates"] = int(arm.get("iterates", 0)) + 1
        has_downstream = activations > 0 or conversions > 0
        if has_downstream:
            arm["consecutiveDeclines"] = 0
        else:
            arm["consecutiveDeclines"] = int(arm.get("consecutiveDeclines", 0)) + 1
            if arm["consecutiveDeclines"] >= max(3, fatigue_limit + 1) and arm.get("status") == "PROVEN":
                arm["status"] = "FATIGUED"
    elif effective_verdict == "KILLED":
        arm["kills"] = int(arm.get("kills", 0)) + 1
        arm["consecutiveDeclines"] = int(arm.get("consecutiveDeclines", 0)) + 1
        if arm["kills"] > int(arm.get("wins", 0)):
            arm["status"] = "GRAVEYARD"
            arm["cooldownUntil"] = cooldown_until
        elif arm["consecutiveDeclines"] >= fatigue_limit:
            arm["status"] = "FATIGUED"


def classify_verdict(metrics, age_hours: float) -> str:
    likes = metrics.likes or 0
    views = metrics.views or 0
    if metrics.authorReplied is True or (metrics.replies or 0) >= 1 or likes >= 3 or views >= 150:
        return "HIT"
    if likes >= 1 or views >= 50:
        return "ITERATE"
    if all(value is None for value in (metrics.likes, metrics.views, metrics.replies, metrics.authorReplied)):
        return "PENDING"
    return "FLOP" if age_hours >= 48 else "PENDING"


def feedback_key(records, record, parse_timestamp):
    sent = parse_timestamp(record.sentAt).replace(microsecond=0)
    slot = sum(r.account == "official" and parse_timestamp(r.sentAt).replace(microsecond=0) == sent
               for r in records[:records.index(record)])
    return dict(kind="reply", at=sent.isoformat(), slot=slot)
