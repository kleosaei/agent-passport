"""Language-aware text normalization, keyword extraction and matching.

Stdlib only. Handles:
  * NFKC normalization, case folding and Latin diacritic folding
  * common Traditional -> Simplified Chinese character folding
  * Latin/Cyrillic/Hangul word tokens (Hangul particles stripped)
  * CJK (Han + Kana) character bigrams with stop-bigrams
  * even sampling when there are more candidates than the keyword limit
"""
import re
import unicodedata

CJK_RUN_RE = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]+")
NON_CJK_WORD_RE = re.compile(r"[^\W_\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]+")
STRIP_PUNCT_RE = re.compile(r"[\s\W_]+")
HANGUL_RE = re.compile(r"[\uac00-\ud7a3]")

# Common Traditional characters folded to their Simplified form so a
# Simplified answer can match a Traditional keyword (and vice versa).
_TRAD_TO_SIMP = str.maketrans({
    "們": "们", "個": "个", "這": "这", "說": "说", "時": "时", "為": "为", "爲": "为",
    "與": "与", "來": "来", "對": "对", "會": "会", "裡": "里", "裏": "里", "後": "后",
    "學": "学", "國": "国", "點": "点", "開": "开", "關": "关", "麼": "么", "樣": "样",
    "還": "还", "進": "进", "過": "过", "現": "现", "實": "实", "發": "发", "動": "动",
    "種": "种", "業": "业", "頭": "头", "義": "义", "樂": "乐", "買": "买", "賣": "卖",
    "費": "费", "價": "价", "錢": "钱", "車": "车", "機": "机", "電": "电", "話": "话",
    "語": "语", "書": "书", "寫": "写", "讀": "读", "識": "识", "記": "记", "憶": "忆",
    "護": "护", "產": "产", "專": "专", "東": "东", "兩": "两", "嚴": "严", "優": "优",
    "兒": "儿", "黨": "党", "內": "内", "冊": "册", "軍": "军", "農": "农", "處": "处",
    "務": "务", "號": "号", "問": "问", "啟": "启", "單": "单", "嗎": "吗", "園": "园",
    "圍": "围", "圖": "图", "團": "团", "壓": "压", "壞": "坏", "備": "备", "複": "复",
    "雜": "杂", "夠": "够", "夢": "梦", "獎": "奖", "奧": "奥", "婦": "妇", "媽": "妈",
    "娛": "娱", "學": "学", "寧": "宁", "寶": "宝", "將": "将", "尋": "寻", "導": "导",
    "層": "层", "屬": "属", "島": "岛", "幣": "币", "師": "师", "帳": "帐", "帶": "带",
    "廣": "广", "廠": "厂", "廳": "厅", "張": "张", "強": "强", "當": "当", "錄": "录",
    "從": "从", "徵": "征", "誌": "志", "態": "态", "戰": "战", "戲": "戏", "戶": "户",
    "擇": "择", "擔": "担", "據": "据", "擺": "摆", "擾": "扰", "數": "数", "斷": "断",
    "無": "无", "舊": "旧", "顯": "显", "曉": "晓", "暫": "暂", "術": "术", "殺": "杀",
    "權": "权", "條": "条", "極": "极", "構": "构", "標": "标", "檢": "检", "歐": "欧",
    "殘": "残", "毀": "毁", "氣": "气", "匯": "汇", "漢": "汉", "滅": "灭", "滿": "满",
    "濟": "济", "熱": "热", "愛": "爱", "爺": "爷", "牆": "墙", "獨": "独", "環": "环",
    "畫": "画", "異": "异", "療": "疗", "盡": "尽", "監": "监", "盤": "盘", "眾": "众",
    "確": "确", "碼": "码", "離": "离", "積": "积", "稱": "称", "穩": "稳", "節": "节",
    "範": "范", "築": "筑", "簡": "简", "簽": "签", "類": "类", "紅": "红", "約": "约",
    "級": "级", "紀": "纪", "純": "纯", "紙": "纸", "細": "细", "終": "终", "組": "组",
    "結": "结", "絕": "绝", "統": "统", "經": "经", "綠": "绿", "維": "维", "網": "网",
    "線": "线", "練": "练", "縣": "县", "總": "总", "績": "绩", "織": "织", "繼": "继",
    "續": "续", "罰": "罚", "羅": "罗", "聖": "圣", "聞": "闻", "聯": "联", "聲": "声",
    "職": "职", "聽": "听", "腦": "脑", "腳": "脚", "臉": "脸", "臨": "临", "臺": "台",
    "莊": "庄", "華": "华", "萬": "万", "葉": "叶", "蓋": "盖", "藍": "蓝", "藥": "药",
    "補": "补", "裝": "装", "製": "制", "見": "见", "規": "规", "視": "视", "覺": "觉",
    "覽": "览", "觀": "观", "計": "计", "訂": "订", "認": "认", "討": "讨", "讓": "让",
    "訓": "训", "議": "议", "講": "讲", "許": "许", "論": "论", "設": "设", "訪": "访",
    "證": "证", "評": "评", "詞": "词", "試": "试", "詩": "诗", "該": "该", "詳": "详",
    "誤": "误", "請": "请", "課": "课", "調": "调", "談": "谈", "誰": "谁", "謝": "谢",
    "變": "变", "貝": "贝", "負": "负", "財": "财", "責": "责", "販": "贩", "貸": "贷",
    "資": "资", "賞": "赏", "賢": "贤", "質": "质", "賴": "赖", "購": "购", "賽": "赛",
    "贈": "赠", "贊": "赞", "贏": "赢", "趕": "赶", "躍": "跃", "軟": "软", "較": "较",
    "載": "载", "輔": "辅", "輕": "轻", "輛": "辆", "輪": "轮", "輸": "输", "轉": "转",
    "辦": "办", "辭": "辞", "邊": "边", "達": "达", "遷": "迁", "選": "选", "遺": "遗",
    "郵": "邮", "鄰": "邻", "醫": "医", "釋": "释", "針": "针", "鈔": "钞", "鋼": "钢",
    "錯": "错", "鍵": "键", "鍾": "钟", "鎮": "镇", "鏡": "镜", "鐵": "铁", "長": "长",
    "門": "门", "間": "间", "閣": "阁", "閱": "阅", "闆": "板", "隊": "队", "陽": "阳",
    "陰": "阴", "陣": "阵", "階": "阶", "際": "际", "隨": "随", "險": "险", "隱": "隐",
    "難": "难", "雲": "云", "靜": "静", "韓": "韩", "頁": "页", "頂": "顶", "項": "项",
    "順": "顺", "須": "须", "預": "预", "領": "领", "題": "题", "額": "额", "顏": "颜",
    "願": "愿", "顧": "顾", "風": "风", "飛": "飞", "飯": "饭", "飲": "饮", "館": "馆",
    "馬": "马", "駕": "驾", "驗": "验", "騎": "骑", "騙": "骗", "驅": "驱", "鬆": "松",
    "鬧": "闹", "魚": "鱼", "鮮": "鲜", "鳥": "鸟", "雞": "鸡", "鹽": "盐", "麥": "麦",
    "麵": "面", "黃": "黄", "齊": "齐", "齡": "龄", "龍": "龙", "幾": "几", "沒": "没",
})

_STOP_WORDS = {"the", "a", "an", "to", "of", "and", "or", "is", "in", "on",
               "for", "with", "before", "after", "that", "this", "you",
               "your", "are", "was", "were", "be", "as", "at", "by", "it",
               "el", "la", "los", "las", "un", "una", "de", "del", "y", "en",
               "le", "les", "des", "du", "et", "est", "une", "der", "die",
               "das", "und", "ist", "ein", "eine", "mit", "für", "den", "dem",
               "и", "в", "на", "не", "что", "это", "как", "для", "по"}

_CJK_STOP_BIGRAMS = {"的是", "是我", "我们", "你们", "他们", "这个", "那个", "一个",
                     "一些", "可以", "不是", "就是", "如果", "因为", "所以", "需要",
                     "进行", "以及", "或者", "然后", "但是", "还是", "这样", "那样",
                     "什么", "怎么", "没有", "已经", "并且", "关于", "对于", "通过",
                     "自己", "一下", "一起", "不会", "不能", "不要", "必须", "以及",
                     # common Japanese particle / auxiliary bigrams
                     "のと", "とき", "につ", "つい", "いて", "して", "する", "した",
                     "ます", "です", "から", "まで", "より", "など", "ため", "よう",
                     "こと", "もの", "され", "られ", "てい", "ている", "および",
                     "または", "による", "対し", "対する", "ではありません"}

_KO_PARTICLES = ("에서", "에게", "한테", "까지", "부터", "보다", "으로", "을", "를",
                 "이", "가", "은", "는", "에", "와", "과", "도", "로", "의", "만")


def has_cjk(text):
    return bool(CJK_RUN_RE.search(text or ""))


def has_hangul(text):
    return bool(HANGUL_RE.search(text or ""))


def fold_chars(text):
    return (text or "").translate(_TRAD_TO_SIMP)


def normalize_text(text):
    """NFKC/NFKD, lowercase, strip Latin diacritics, fold Traditional Chinese."""
    raw = "" if text is None else str(text)
    decomposed = unicodedata.normalize("NFKD", raw).lower()
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return fold_chars(unicodedata.normalize("NFC", stripped))


def compact_text(text):
    return STRIP_PUNCT_RE.sub("", normalize_text(text))


def ko_stem(word):
    for particle in _KO_PARTICLES:
        if word.endswith(particle) and len(word) - len(particle) >= 2:
            return word[:-len(particle)]
    return word


def word_tokens(text):
    norm = normalize_text(text)
    out = []
    for w in NON_CJK_WORD_RE.findall(norm):
        if len(w) > 2 or (len(w) >= 2 and has_hangul(w)):
            if w not in _STOP_WORDS:
                out.append(w)
        if has_hangul(w):
            stem = ko_stem(w)
            if stem != w and len(stem) >= 2:
                out.append(stem)
    return out


def cjk_bigrams(text):
    norm = normalize_text(text)
    grams = []
    for run in CJK_RUN_RE.findall(norm):
        if len(run) == 1:
            grams.append(run)
        else:
            for i in range(len(run) - 1):
                bg = run[i:i + 2]
                if bg not in _CJK_STOP_BIGRAMS:
                    grams.append(bg)
    return grams


def _sample_even(items, limit):
    """Pick at most ``limit`` items evenly, always covering the first and last."""
    if limit <= 0:
        return []
    if len(items) <= limit:
        return items[:limit]
    if limit == 1:
        return [items[0]]
    picked = []
    last = len(items) - 1
    for i in range(limit):
        idx = int(round(i * last / float(limit - 1)))
        if items[idx] not in picked:
            picked.append(items[idx])
    return picked


def keywords(text, limit=16):
    """Extract grading keywords from any language.

    Latin/Cyrillic/Hangul words are used as-is (Korean particles stripped);
    CJK runs use overlapping character bigrams. Candidates spanning the whole
    text are sampled evenly so long sentences are not truncated to their
    first few words.
    """
    candidates = []
    for token in word_tokens(text) + cjk_bigrams(text):
        if token not in candidates:
            candidates.append(token)
    out = _sample_even(candidates, limit)
    if not out:
        out = list(compact_text(text)[:limit])
    return out


def match_keywords(kws, answer):
    ans = normalize_text(answer)
    compact = compact_text(answer)
    tokens = set(word_tokens(answer))
    tokens.update(cjk_bigrams(answer))
    tokens.update(NON_CJK_WORD_RE.findall(ans))
    hits = []
    for k in kws:
        if k in ans or k in tokens or (has_cjk(k) and k in compact):
            hits.append(k)
    return hits


def strength_matches(strength, task_text):
    s = normalize_text(strength).strip()
    if not s:
        return False
    task_norm = normalize_text(task_text)
    tokens = set(word_tokens(task_text))
    tokens.update(cjk_bigrams(task_text))
    tokens.update(NON_CJK_WORD_RE.findall(task_norm))
    if s in tokens:
        return True
    if has_cjk(s):
        sc = STRIP_PUNCT_RE.sub("", s)
        return bool(sc) and sc in compact_text(task_text)
    if " " in s and re.search(r"(?<!\w)" + re.escape(s) + r"(?!\w)", task_norm):
        return True
    return False


def guess_text_lang(text):
    """Rough script-based language guess used by markdown import."""
    text = text or ""
    sample = text[:4000]
    if not sample.strip():
        return "en"
    kana = len(re.findall(r"[\u3040-\u30ff]", sample))
    han = len(re.findall(r"[\u4e00-\u9fff]", sample))
    hangul = len(re.findall(r"[\uac00-\ud7a3]", sample))
    if kana >= 3 and kana + han >= 4:
        return "ja"
    if hangul >= 4:
        return "ko"
    if han >= 4 and han * 10 >= max(1, len(sample)):
        if re.search(r"[們個這說時為與來對會裡後學國點開關麼樣還進過現實現發種業頭義樂買賣]", sample):
            return "zh-TW"
        return "zh-CN"
    if re.search(r"[\u0600-\u06ff]", sample):
        return "ar"
    if re.search(r"[\u0590-\u05ff]", sample):
        return "he"
    if re.search(r"[\u0e00-\u0e7f]", sample):
        return "th"
    if re.search(r"[\u0400-\u04ff]", sample):
        return "ru"
    return "en"
