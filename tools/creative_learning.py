"""Pure creative diagnostics. Inputs are anonymous categories and aggregate observations."""
from collections import Counter, defaultdict
from statistics import median


# Family gates come from the workspace. Each row describes a spoken zh-TW hook formula:
# (formula, opener_template, spoken_example, on_screen_card, evidence_to_show, trap_to_avoid)
HOOK_RULES = (
    "口播首句與畫面字分開寫：畫面字更短更直（<= 10 中文字 / <= 6 英文字），靜音 1 秒內讀完。",
    "零鋪陳：砍掉招呼、前言和「今天想分享」，直接從原本第 6 秒才講到的那句話開頭。",
    "講出真數字或真名稱：「很多」「很久」「很貴」不是證據，換成金額、天數、步驟或工具名。",
    "第一幀就要動起來：0:00 就要有畫面變化與核心文字卡，不要用靜態臉浪費前 2 秒。",
    "專屬度測試：如果這句 Hook 換成同業也能照念，就不是你的 Hook；塞進只有你能講的代價或實測細節。",
    "過半前兌現承諾：Hook 開的支票要在影片過半前交出核心證據，否則留存會直接掉光。",
)

CATALOG = {
    "news_shock": [
        (
            "release_demo",
            "看我把 {真實對象} 丟進剛開放的 {新功能}，3 秒直接變這樣。",
            "看我把競品爆文丟進剛開放的 Claude，3 秒直接拆出結構。",
            "看這 3 秒",
            "手已經在操作、畫面馬上看到結果的實機錄影",
            "讓結果等超過 8 秒才出現；慢的話先把成果剪到最前面",
        ),
        (
            "rule_change",
            "你的 {平台/規則} {日期} 就要改了，在這之前先把 {這個動作} 改掉。",
            "你的 IG 九宮格裁切這週就要改了，發下一支前先把封面重調。",
            "發下一支前先改",
            "官方公告日期、適用對象與修改前後畫面",
            "製造假截止日；假緊迫一次，以後每則通知都沒人信",
        ),
        (
            "unexpected_access",
            "{平台} 剛正式開放這免費功能，把我每天 {耗時} 的 {繁瑣動作} 直接砍掉。",
            "IG 剛正式開放這免費功能，把我每天 30 分鐘手動排程直接砍掉。",
            "不用等候補了",
            "實際開放資格、操作畫面與明確限制",
            "只秀新東西不講解決了什麼麻煩，沒利害關係就像業配廣告",
        ),
        (
            "first_run",
            "凌晨剛實測完 {新功能}，第一個結果直接打臉官方說法。",
            "凌晨剛實測完新版排程工具，跑 10 支片後第一個結果直接打臉。",
            "凌晨實測結果",
            "未剪掉關鍵步驟與失敗畫面的第一次實測錄影",
            "把單次測試講成所有人必然結果，或漏掉前置條件",
        ),
    ],
    "proof_number": [
        (
            "time_delta",
            "以前做 {這件事} 要花 {長耗時}，現在只要 {短耗時}。",
            "以前寫一份提案要花 5 小時，現在 20 分鐘直接交件。",
            "5 小時 → 20 分鐘",
            "等量任務的前後計時與實際操作畫面",
            "誇張到沒人信的比例（40 小時變 4 秒就算是真的也會被當騙人）",
        ),
        (
            "cost_delta",
            "我拆了兩張真實帳單：每月多付 {差額} 到底白花在哪。",
            "我拆了兩張真實帳單：每月多付 3,000 到底白花在哪。",
            "3,600 vs 600",
            "同期間同用量的真實帳單明細",
            "漏算必要加購或隱藏費用，被留言拆穿會直接掉信任",
        ),
        (
            "loss",
            "漏做 {這一個動作}，讓我直接賠掉 {具體金額或代價}。",
            "漏寫一個合約條款，讓我直接賠掉 18 萬。",
            "18 萬的教訓",
            "已核實的真實損失數字與出事當下的細節",
            "用假代價充數（「失去內心平靜」不是數字，觀眾一聽就滑走）",
        ),
        (
            "receipt",
            "我連續 {N 天} 每天 {做一件事}，真實後台數字比我想的 {反差結果}。",
            "我連發 60 天 Reels，真實後台私訊數比我想的少一半。",
            "60 天真實後台",
            "直接錄影展示真實後台報表與完整分母",
            "只用嘴講數字卻不秀後台截圖，或只挑表現最好的一天",
        ),
        (
            "replacement",
            "這個月付 {低價} 的工具，換掉我原本每月花 {高價} 請的 {舊方案}。",
            "這個月付 390 的工具，換掉我原本每月花 6 萬請的外包。",
            "6 萬 → 390",
            "逐步功能對照與真實取代比例",
            "把只取代 60% 的工作誇成 100%，留言區會直接打臉",
        ),
        (
            "failure_rate",
            "我的前 {N} 支 {作品} 全都只有 {低數字}，第 {N+1} 支改一件事直接翻盤。",
            "我的前 47 支 Reels 平均只有 300 觀看，第 48 支破 40 萬只改了 1 件事。",
            "47 支全涼，直到改這個",
            "同條件失敗與成功紀錄，並點出唯一可複製的改變",
            "講到最後變「運氣好」，沒有可複製的單一變因就沒價值",
        ),
        (
            "step_count",
            "這 {N} 行 {具體產出物} 直接拿去抄，我花了 {時間} 踩坑才改順。",
            "這 4 行跟進私訊直接拿去抄，我花了 2 年踩坑才改順。",
            "直接拿去抄",
            "把完整可截圖的範本或步驟直接放上畫面",
            "畫面不給截圖或把關鍵步驟藏進剪接，沒東西能存就沒人收藏",
        ),
        (
            "what_if",
            "實測 {N 天} 推演：把 {具體條件} 從第 1 天跑到第 {N} 天，最後直接差 {具體數字}。",
            "實測 30 天推演：把 IG 留言私訊全關掉，第 1 天到第 30 天直接少接 40 單。",
            "DAY 0 → DAY 30",
            "真實時間軸節點（Day 1 / Day 7 / Day 30）的後台數據與轉折畫面",
            "憑空編造假劇本不給實測分母；每個時間節點都要有可核實依據",
        ),
    ],
    "pain_question": [
        (
            "repeat_work",
            "如果你 {具體卡關狀況}，接下來 {短時間} 直接幫你解掉。",
            "如果你的 Reels 有觀看卻沒追蹤，接下來 40 秒直接解掉。",
            "有觀看沒追蹤？",
            "卡關畫面與 40 秒內可直接照做的修法",
            "條件寫太泛（「如果你想變強」篩不出任何人，要寫到痛處）",
        ),
        (
            "missing_step",
            "「{客群原話提問}？」我每週至少被問三次。",
            "「怎麼穩定日更又不討厭拍片？」我每週至少被問 3 次。",
            "每週被問爆",
            "直接回答原話問題的檢查步驟與反例",
            "把客群口語改寫得太像教科書，要保留他們真的會搜尋的原字",
        ),
        (
            "handoff",
            "接案報價不到 {門檻} 的人：這頁你一直沒改的 {東西}，正在害你掉單。",
            "接案報價不到 3 萬的人：這頁你一直沒改的報價單，正在害你掉單。",
            "報價低於 3 萬看這",
            "具體卡住的交接點或掉單頁面實例",
            "點名範圍太大（「創業者」「老闆」不夠精準，加金額或階段才打得中）",
        ),
        (
            "diagnosis",
            "你還在每天花 {具體時間} 手動 {重複動作}，卻連 {基本結果} 都沒有？",
            "你還在每天花 2 小時手動轉貼 4 個平台，卻連 100 觀看都沒有？",
            "每天白花 2 小時？",
            "拆開前後兩段指標指出真正掉分的那一段",
            "只泛問效率不點出具體重複動作與後果",
        ),
        (
            "choice",
            "預算只有 {限制}、每週剩 {時間}，這兩個做法你該先砍哪一個？",
            "預算只有 3,000、每週剩 2 小時，日更跟投廣你該先砍哪一個？",
            "剩 2 小時該選誰？",
            "兩個可行選項在同條件下的實測代價",
            "兩邊都說「看情況」不敢下判斷；外交辭令等於沒有結局",
        ),
    ],
    "contrarian_truth": [
        (
            "counterexample",
            "沒人敢告訴你，你最努力做的 {常見建議} 其實正在拉低 {指標}。",
            "沒人敢告訴你，你的前 30 支 Reels 本來就會涼掉。",
            "前 30 支本來就會涼",
            "可核實的反例數據與背後原因",
            "講一個全網已經講爛的道理；留言還沒看完就點頭就不是真相",
        ),
        (
            "hidden_cost",
            "你根本不需要 {大家說一定要的東西}，你只需要 {真正有效的替代}。",
            "你根本不需要先找完美定位，你只需要 1 個叫得出名字的買家。",
            "你不需要完美定位",
            "拆掉門檻後立即可執行的具體替代方案",
            "只說「不需要 X」卻不給替代做法；後半句才是整支片的價值",
        ),
        (
            "wrong_fix",
            "你把 {這件事} 做反了，而且不怪你，因為 {真正陷阱}。",
            "你把 IG 文案寫反了，而且不怪你，第一行後面全被摺疊了。",
            "第一行後面全被摺",
            "錯誤做法與改正後在同一頁面上的對照",
            "漏掉「而且不怪你」的緩衝；直接罵觀眾做錯只會讓人滑走",
        ),
        (
            "reversal",
            "「{客群真實反對藉口}。」好，這是不靠 {那件事} 一樣有效的版本。",
            "「我不想露臉拍片。」好，這套 30 秒不露臉版本一樣能出單。",
            "「我不想露臉」",
            "不靠該條件也跑出真實結果的實機示範",
            "自己腦補反對意見；直接從留言或私訊原封不動抓原話",
        ),
        (
            "tradeoff",
            "我在 {行業/角色} 待了 {N} 年，這是我們從來不會寫進簡報的真相。",
            "我在代操公司待了 6 年，這是報價單裡從來不會寫的真相。",
            "待了 6 年的實話",
            "同條件真實利弊與業內實際運作細節",
            "預告爆猛料結果只講官網簡介，留言區會直接開罵",
        ),
        (
            "wrong_metric",
            "為什麼你帳面 {虛榮指標} 翻倍，真正 {核心目標} 卻一毛沒多？",
            "為什麼你的 Reels 觀看破萬，私訊跟成交卻全部歸零？",
            "破萬觀看零成交",
            "同期間虛榮指標與轉換指標並列對照",
            "混用不同時間或不同母體的數據，或沒指出該改追哪一個指標",
        ),
    ],
    "imperative_stop": [
        (
            "pause_check",
            "別再 {大家常犯的高成本習慣} 了。改成 {具體替代動作}。",
            "別再一天發 3 篇文了。改發 1 篇，把 30 分鐘拿去回留言。",
            "別再一天發 3 篇",
            "錯誤習慣的真實損失與替代做法的前後對照",
            "叫人別做根本沒人在做的事；必須是觀眾馬上承認自己中槍的習慣",
        ),
        (
            "irreversible",
            "先別按下 {不可逆高風險動作}，漏掉這 1 步帳號直接救不回來。",
            "先別把舊貼文全刪光，刪錯 1 步帳號權重直接掉 3 週。",
            "先別刪舊貼文",
            "風險畫面、具體後果與安全替代（如典藏）",
            "只有恐嚇警告卻沒給安全替代做法，或把可復原操作說成不可逆",
        ),
        (
            "duplicate",
            "不要再 {盲目重試或連發動作}，超過 {上限} 會直接觸發 {懲罰}。",
            "不要再狂重送私訊腳本，超過每小時 30 則帳號直接被鎖 7 天。",
            "超過 30 則直接鎖",
            "平台限額、狀態查詢步驟與安全頻率",
            "沒講清楚具體門檻與查狀態步驟，只喊小心",
        ),
        (
            "scope",
            "千萬別把 {這套設定} 直接套到全部 {對象}，這 {N} 種例外會直接翻車。",
            "千萬別把自動回覆全開給每篇貼文，這 2 種關鍵字會直接洗版翻車。",
            "這 2 種直接翻車",
            "明確的適用邊界與翻車例外實例",
            "沒舉出具體例外情境，讓觀眾覺得只是空洞提醒",
        ),
    ],
}
FORMULAS = {row[0]: family for family, rows in CATALOG.items() for row in rows}
REEL = {
    "visual": ("result", "screen", "split", "motion", "scene", "diagram"),
    "spoken": ("question", "claim", "story", "warning", "instruction"),
    "overlay": ("number", "contrast", "label", "question", "outcome"),
    "payoff": ("early_demo", "late_demo", "early_receipt", "late_receipt", "steps", "live_edit", "timeline"),
}
# Productive combinations name previously unseen structures without retaining captions or handles.
SHAPE = (("scene", "object", "number", "dialogue", "result"),
         ("contrast", "gap", "reversal", "sequence", "constraint"),
         ("demo", "chart", "receipt", "checklist", "story"))
RATES = {"hold": ("held3", "starts", "visual"),
         "finish": ("completed", "held3", "payoff"),
         "share": ("shares", "reach", "presentation")}
COUNTERS = {"starts", "held3", "completed", "reach"}
POINTS = {"scroll_stop_bite": 25, "reader_first_value": 25, "format_fit": 20,
          "conversion_mechanic": 15, "voice_hygiene": 15, "judge": 100}


class CreativeError(ValueError):
    """Safe, input-independent guidance for operators."""


def require(ok, message):
    if not ok:
        raise CreativeError(message)


def discovery(name):
    parts = name.split(".")
    return len(parts) == 4 and parts[0] == "probe" and all(
        term in allowed for term, allowed in zip(parts[1:], SHAPE))


def guide(families):
    return {
        family: [
            dict(formula=name, opener=line, example=sample, onScreen=card, evidence=proof, avoid=trap)
            for name, line, sample, card, proof, trap in CATALOG[family]
        ]
        for family in families
    }


def validate_tags(row, platform):
    if "formula" in row:
        name = row["formula"]
        require(isinstance(name, str) and (discovery(name) or
                (name in FORMULAS and FORMULAS[name] == row.get("hook"))), "Formula and hook disagree")
    if row.keys() & REEL.keys():
        require(platform == "instagram" and all(row.get(k) in allowed for k, allowed in REEL.items()),
                "Supply all four Reel tags on Instagram only")


def validate_prediction(scores):
    require(isinstance(scores, dict) and POINTS.keys() - {"judge"} <= scores.keys() <= POINTS.keys(),
            "Supply the five original subscores and optional judge")
    for key, value in scores.items():
        require(type(value) in (float, int) and 0 <= value <= POINTS[key], "Invalid score")


def validate_counts(metrics, platform):
    if metrics.keys() & {"starts", "held3", "completed"}:
        require(platform == "instagram" and "starts" in metrics, "Reel observations require starts")
        require(metrics["starts"] >= metrics.get("held3", metrics["starts"]) >= metrics.get("completed", 0),
                "Check Reel counts for the same cohort")


def audit(groups):
    """One preselected cohort per distinct reference account, no cross-account view ranking."""
    require(isinstance(groups, list) and groups, "Supply one array per reference account")
    counts = defaultdict(Counter)
    used, top_n, bottom_n = 0, 0, 0
    for group in groups:
        require(isinstance(group, list), "Expected a list of comparable posts")
        for item in group:
            require(isinstance(item, dict) and item.keys() == {"views", "formula"}
                    and type(item["views"]) is int and 0 <= item["views"] <= 10**9
                    and isinstance(item["formula"], str)
                    and (item["formula"] == "unknown" or item["formula"] in FORMULAS or discovery(item["formula"])), "Invalid reference row")
        if len(group) < 6:
            continue
        rows = sorted(group, key=lambda x: x["views"])
        size = len(rows) // 3
        low, high = rows[size - 1]["views"], rows[-size]["views"]
        if low >= high or median(x["views"] for x in rows) == 0:
            continue
        # Keep ties together without putting middling posts on both sides.
        bottom = Counter(x["formula"] for x in rows if x["views"] <= low)
        top = Counter(x["formula"] for x in rows if x["views"] >= high)
        nt, nb = sum(top.values()), sum(bottom.values())
        used += 1
        top_n += nt
        bottom_n += nb
        for key in top.keys() | bottom.keys():
            counts[key].update(top=top[key], bottom=bottom[key],
                               wins=int(top[key]*nb > bottom[key]*nt),
                               losses=int(top[key]*nb < bottom[key]*nt))
    report = []
    for name, count in sorted(counts.items()):
        candidate = name != "unknown" and count["wins"] >= 2 and count["wins"] > count["losses"]
        report.append(dict(formula=name, **count, candidate=candidate,
                           newStructure=discovery(name)))
    return dict(cohorts=used, skipped=len(groups)-used, top=top_n, bottom=bottom_n,
                evidence=report, hypotheses=[r["formula"] for r in report if r["candidate"]])


def diagnostics(posts, policy):
    """Compare only to earlier mature Reels of the same format. Missing counters stay absent."""
    history = defaultdict(list)
    findings = []
    for row in posts:
        m = row[48]
        rates = {}
        action = None
        for name, (num, den, test) in RATES.items():
            if num not in m or m.get(den, 0) < max(1, policy["minPostViews"]):
                continue
            value = m[num] / m[den]
            prior = history[row["format"], name]
            ready = len(prior) >= policy["minTrials"] and len({d for d, _ in prior}) >= policy["minDays"]
            baseline = median(v for _, v in prior) if ready else None
            rates[name] = dict(rate=round(value, 4), n=len(prior), median=baseline)
            if action is None and baseline is not None and value < baseline:
                action = test
            prior.append((row["day"], value))
        if rates:
            findings.append(dict(at=row["at"], slot=row["slot"], rates=rates,
                                 test=None if m["negative"] else action))
    return findings[-5:]


def calibration(posts, reward):
    """Disjoint day pairs per dimension. Earlier and later pairs must agree before changing influence."""
    by_context = defaultdict(list)
    for row in posts:
        if "prediction" in row:
            by_context[row["format"], row["scenario"], row["persona"]].append(row)
    votes = defaultdict(list)
    for (fmt, _, _), rows in by_context.items():
        for key in POINTS:
            first = None
            for row in rows:
                if key not in row["prediction"]:
                    continue
                if first is None:
                    first = row
                    continue
                if row["day"] == first["day"]:
                    continue
                delta = row["prediction"][key] - first["prediction"][key]
                # Never compare measured conversions with missing attribution.
                if any((k in row[48]) != (k in first[48]) for k in
                       ("conversions", "activations", "dms", "saves", "shares")):
                    first = row
                    continue
                actual = reward(row) - reward(first)
                if actual and delta:
                    votes[fmt, key].append((row["day"], delta * actual > 0))
                first = None
    report = defaultdict(dict)
    for (fmt, key), pairs in votes.items():
        pairs.sort()
        # Avoid counting a busy day as several independent validations.
        daily = defaultdict(list)
        for day, hit in pairs:
            daily[day].append(hit)
        observations = [sum(hits)/len(hits) for hits in daily.values()]
        weight = 1.0
        if len(observations) >= 6:
            earlier, later = observations[-6:-3], observations[-3:]
            if max(sum(earlier), sum(later)) <= 1 and sum(earlier + later) <= 1:
                weight = 0.5
            elif min(sum(earlier), sum(later)) >= 2 and sum(earlier + later) >= 5:
                weight = 1.25
        report[fmt][key] = dict(pairs=len(pairs), days=len(daily), weight=weight,
                                accuracy=round(sum(hit for _, hit in pairs)/len(pairs), 3))
    return dict(report)


def score_pool(pool, weights, judged):
    """Use only survivors. Keep original penalties and store raw, never adjusted, forecasts."""
    require(isinstance(pool, list) and 1 <= len(pool) <= 6, "Expected one to six survivors")
    scored = []
    for index, item in enumerate(pool):
        require(item["passed_hard_gates"] is True and not item["hard_failures"], "Disqualified candidate")
        scores = dict(item["subscores"])
        if "tw_voice_hygiene" in scores:
            scores["voice_hygiene"] = scores.pop("tw_voice_hygiene")
        require("judge" not in scores, "Judge score must come from the blind round")
        if judged and len(pool) > 1:
            points = item["llmPoints"]
            require(type(points) in (float, int) and points % 0.5 == 0, "Missing or invalid blind judge points")
            scores["judge"] = round(100 * points / (len(pool) - 1), 2)
        validate_prediction(scores)
        total = item["total_score"]
        require(type(total) in (float, int) and 0 <= total <= 100, "Invalid raw total")
        adjusted = total
        for key, value in scores.items():
            weight = weights.get(key, {}).get("weight", 1)
            adjusted += (value / 10 * weight if key == "judge" else value * (weight - 1))
        scored.append(dict(index=index, hook=item["hook_family"], prediction=scores,
                           priority=round(adjusted, 3)))
    if judged and len(pool) > 1:
        require(sum(item["llmPoints"] for item in pool) == len(pool)*(len(pool)-1)/2,
                "Blind judge round incomplete")
    return sorted(scored, key=lambda item: -item["priority"])
