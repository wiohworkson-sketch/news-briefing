"""카톡으로 보내는 카드 이미지 2장을 그린다: 1장 분야별 뉴스(render), 2장 시장 지표(render_market)."""
from datetime import date
from functools import lru_cache
from itertools import groupby
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, MAX_H = 900, 1300  # 카톡이 더 긴 이미지를 자를 수 있어, 지금까지 문제없던 높이 안에 맞춘다
S = 2                 # 2배로 그린 뒤 줄여서 모서리와 글자를 매끄럽게
PAD = 40
INNER = W - PAD * 2
PAPER, WHITE, INK, SUB, LINE, SAND = "#fbf8f2", "#ffffff", "#12161d", "#454b57", "#dcd7cb", "#f1ece1"
NAVY, BLACK, ORANGE, PEACH, PEACH_LINE = "#12213a", "#12171e", "#d2441a", "#fff0ea", "#f0c4b0"
RED, DOWN = "#c8232c", "#1f55c4"
ARROW = {"up": ("▲", RED), "down": ("▼", DOWN)}
CALL = {"갭상승": "up", "강보합": "up", "약보합": "down", "갭하락": "down"}
SECTIONS = [("증시·경제", "증시·경제", "#0f5c6e"), ("부동산", "부동산", "#1f6b4f"), ("정치·국제", "정치·국제", "#6b4a22"),
            ("IT·AI", "IT·AI", "#234b8c"), ("바이오·제약", "바이오", "#9c2a58"), ("사회·생활", "사회·생활", "#5a3d8f")]
NAMES = {"美10년물": "미 국채10Y", "WTI유가": "WTI", "美반도체": "필라반도체", "한국ETF": "한국 ETF"}
BIG = ("원/달러", "원/100엔", "美10년물", "WTI유가", "금", "비트코인")  # 맨 위에 크게
TINT = {"up": ("#fdeeed", "#f0c6c4"), "down": ("#ebf1fc", "#c3d3f1")}
SERIF = Path(__file__).parent.parent / "assets/ChosunSm.ttf"  # 조선신명조 (조선일보사, 무료 배포·수정 금지)
FALLBACK = {  # 조선신명조에 없는 글자(—, 일부 기호)용
    True: ["/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", "C:/Windows/Fonts/malgunbd.ttf"],
    False: ["/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", "C:/Windows/Fonts/malgun.ttf"],
}


@lru_cache(maxsize=None)
def _font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(SERIF, size * S)


@lru_cache(maxsize=None)
def _fallback(size: int, bold: bool) -> ImageFont.FreeTypeFont:
    for path in FALLBACK[bold]:
        if Path(path).exists():
            # .ttc 파일의 1번 = 한국어(KR) 글꼴
            return ImageFont.truetype(path, size * S, index=1 if path.endswith(".ttc") else 0)
    return _font(size)


@lru_cache(maxsize=None)
def _has(ch: str) -> bool:
    """조선신명조에 있는 글자인가 (없으면 빈 네모와 똑같이 그려진다)."""
    f = _font(24)
    return ch.isspace() or bytes(f.getmask(ch)) != bytes(f.getmask("\uffff"))


def _parts(text: str, size: int, bold: bool) -> list[tuple[str, ImageFont.FreeTypeFont]]:
    return [("".join(g), _font(size) if ok else _fallback(size, bold)) for ok, g in groupby(text, _has)]


def _width(text: str, size: int, bold: bool = False) -> float:
    return sum(font.getlength(part) for part, font in _parts(text, size, bold)) / S


class _Card:
    """위에서 아래로 쌓아 그리는 카드. y = 다음에 그릴 위치."""

    def __init__(self, page, no, color, label, title):
        self.img = Image.new("RGB", (W * S, 2600 * S), PAPER)
        self.d = ImageDraw.Draw(self.img)
        self.y = 126
        self.d.rectangle([0, 0, W * S, self.y * S - 1], color)
        self.d.rectangle([0, (self.y - 6) * S, W * S, self.y * S - 1], ORANGE)
        day = date.fromisoformat(page["date"])
        self.text(PAD, 32, f"{label} · 0{no} / 02", 24, "#eba489" if no == 1 else "#a9b8d2", True)
        self.text(W - PAD, 32, f"{day:%Y.%m.%d} {'월화수목금토일'[day.weekday()]}요일", 24, "#e3e7ee", False, "r")
        self.text(PAD, 80, title, 48, WHITE, True)

    def box(self, x, y, w, h, fill, line=None, r=16, lw=2):
        self.d.rounded_rectangle([x * S, y * S, (x + w) * S - 1, (y + h) * S - 1], r * S, fill, line, lw * S if line else 0)

    def text(self, x, y, text, size, color=INK, bold=False, align="l", width=None, low=24):
        """세로 가운데(y)에 맞춰 한 줄을 쓴다. width를 넘으면 low까지 글씨를 줄이고, 그래도 넘치면 …"""
        while width and size > low and _width(text, size, bold) > width:
            size -= 1
        if width and _width(text, size, bold) > width:
            while text and _width(text + "…", size, bold) > width:
                text = text[:-1]
            text += "…"
        x -= {"l": 0, "m": 0.5, "r": 1}[align] * _width(text, size, bold)
        # 글자마다 높이가 달라도 같은 줄은 나란하도록 기준선을 고정
        for part, font in _parts(text, size, bold):
            # 신명조는 굵은 글꼴이 따로 없어, 획에 테두리를 둘러 굵게 만든다
            self.d.text((x * S, (y + size * 0.36) * S), part, color, font, anchor="ls",
                        stroke_width=size * S * (0.026 if bold else 0.012))
            x += font.getlength(part) / S

    def runs(self, x, y, parts, size, bold=True):
        """색이 다른 글자를 한 줄에 이어 쓴다."""
        for t, color in parts:
            self.text(x, y, t, size, color, bold)
            x += _width(t, size, bold)

    def heading(self, title, note=""):
        self.text(PAD, self.y + 18, title, 31, INK, True)
        self.text(W - PAD, self.y + 20, note, 24, SUB, False, "r")
        self.y += 44

    def pill(self, x, y, text, color, size=24, w=None, h=38):
        w = w or _width(text, size, True) + 32
        self.box(x, y, w, h, color, r=10 if h > 38 else h // 2)
        self.text(x + w / 2, y + h / 2, text, size, WHITE, True, "m", width=w - 16, low=20)

    def foot(self, left, right):
        self.text(PAD, self.y + 14, left, 24, SUB)
        self.text(W - PAD, self.y + 14, right, 24, ORANGE, True, "r")
        self.y += 36

    def save(self, path: Path) -> int:
        path.parent.mkdir(parents=True, exist_ok=True)
        h = min(round(self.y), MAX_H)
        self.img.crop((0, 0, W * S, h * S)).resize((W, h), Image.LANCZOS).save(path, "PNG", optimize=True)
        return h


def _title(item: dict) -> str:
    return item.get("kakao_title") or item["title"]


def _pinned(b: dict) -> list[tuple[str, dict]]:
    """주요 뉴스 칸: 항공·에어프레미아·타이어·타이어뱅크에서 한 건씩 (없는 분야는 뺀다)."""
    out = []
    for field, company in (("항공", "에어프레미아"), ("타이어", "타이어뱅크")):
        items = [it for k in b.get("keywords", []) if k["keyword"].startswith(field) for it in k["items"]]
        own = [it for it in items if company in it["title"] + _title(it)]
        rest = sorted((it for it in items if it not in own), key=lambda it: "유가" in _title(it))  # 유가 기사는 뒤로
        out += [(name, group[0]) for name, group in ((field, rest), (company, own)) if group]
    return out


def _change(m: dict) -> str:
    """등락 표시. 환율은 '2.6'처럼 단위가 없어 '원'을 붙인다."""
    return m["change"] + ("원" if m["text"].endswith("원") and m["change"][-1:].isdigit() else "")


def _markets(c: _Card, page: dict, g: int) -> None:
    big = sorted((m for m in page.get("markets", []) if m["name"] in BIG), key=lambda m: BIG.index(m["name"]))
    small = page.get("outlook_markets", [])
    w = (INNER - 24) / 3
    if big:
        c.heading("환율 · 금리 · 원자재", "전일 대비")
        for i, m in enumerate(big):
            x, y = PAD + i % 3 * (w + 12), c.y + i // 3 * 126
            arrow, color = ARROW.get(m["direction"], ("", SUB))
            fill, line = TINT.get(m["direction"], (WHITE, LINE))
            c.box(x, y, w, 117, fill, line)
            c.d.rectangle([x * S, (y + 14) * S, (x + 6) * S, (y + 103) * S], color)
            c.text(x + 22, y + 20, NAMES.get(m["name"], m["name"]), 26, INK, True)
            c.text(x + 22, y + 57, m["text"], 47, INK, True, width=w - 34)
            c.text(x + 22, y + 98, f"{arrow} {_change(m)}", 27, color, True)
        c.y += -(-len(big) // 3) * 126 - 9 + g
    if small:
        latest = max((m.get("date") or "" for m in small), default="")
        day = date.fromisoformat(latest) if latest else None
        c.heading("전일 마감 지수", f"{day.month}월 {day.day}일({'월화수목금토일'[day.weekday()]}) 마감 기준" if day else "")
        for i, m in enumerate(small):
            x, y = PAD + i % 3 * (w + 12), c.y + i // 3 * 81
            arrow, color = ARROW.get(m["direction"], ("", SUB))
            c.box(x, y, w, 72, SAND, r=12)
            change = f"{arrow}{_change(m)}"
            c.text(x + 14, y + 19, NAMES.get(m["name"], m["name"]), 24, SUB, True, low=20)
            c.text(x + w - 14, y + 50, change, 24, color, True, "r")
            c.text(x + 14, y + 50, m["text"], 32, INK, True, width=w - 40 - _width(change, 24, True), low=20)
            if m.get("date") and m["date"] < latest:
                c.text(x + w - 14, y + 19, "(지연)", 24, RED, True, "r")
        c.y += -(-len(small) // 3) * 81 - 9 + g


def _checks(m: dict) -> list[tuple[list, str]]:
    """체크포인트 3칸: 밤사이 변수 / 강세·약세 예상 업종 / 주요 일정. (제목 조각들, 설명)"""
    out = []
    if m["overnight"]:
        out.append(([(m["overnight"][0], INK)], m["overnight"][1:3]))
    up, down = m["sectors_up"], m["sectors_down"]
    if up or down:
        for n in (2, 1):  # 이름이 길어 한 줄을 넘으면 업종을 하나씩만
            parts = [(f"▲강세 {'·'.join(s['sector'] for s in up[:n])}", RED)] if up else []
            parts += [("   ", INK)] if up and down else []
            parts += [(f"▼약세 {'·'.join(s['sector'] for s in down[:n])}", DOWN)] if down else []
            if sum(_width(t, 24, True) for t, _ in parts) <= INNER - 130:
                break
        out.append((parts, [s[0]["reason"] for s in (up, down) if s and s[0].get("reason")]))
    if m["events"]:
        out.append(([(m["events"][0], INK)], m["events"][1:3]))
    return out


def _outlook(page: dict, g: int, lines: int) -> _Card:
    b, m = page["briefing"], page["briefing"]["market"]
    c = _Card(page, 2, NAVY, "MORNING MARKET BRIEF", "오늘의 시장 지표 · 체크포인트")
    c.y += g
    _markets(c, page, g)

    c.d.rectangle([PAD * S, c.y * S, (PAD + 8) * S, (c.y + 76) * S], NAVY)
    c.text(PAD + 26, c.y + 14, "오늘 시초가 예상", 25, ORANGE, True)
    parts = []
    for name, call in (("코스피", m["kospi_open"]), ("코스닥", m["kosdaq_open"])):
        arrow, color = ARROW.get(CALL.get(call), ("", SUB))
        parts += [(f"{name} ", INK), (f"{arrow} {call}".strip(), color), ("     ", INK)]
    c.runs(PAD + 26, c.y + 54, parts, 38)
    c.text(W - PAD, c.y + 14, m["night_futures"], 25, SUB, False, "r", width=INNER - 240)
    c.y += 76 + g

    checks = _checks(m)
    if checks:
        c.heading("오늘의 체크포인트")
    for i, (parts, notes) in enumerate(checks):
        rows = [n for n in notes if n][:lines]
        h = 54 + 31 * len(rows)
        c.box(PAD, c.y, INNER, h, WHITE, LINE)
        c.text(PAD + 48, c.y + h / 2, f"0{i + 1}", 38, ORANGE, True, "m")
        c.d.line([(PAD + 92) * S, (c.y + 16) * S, (PAD + 92) * S, (c.y + h - 16) * S], LINE, 2 * S)
        x, room = PAD + 112, INNER - 130
        size = 30
        while size > 24 and sum(_width(t, size, True) for t, _ in parts) > room:
            size -= 1
        if len(parts) == 1:
            c.text(x, c.y + 27, parts[0][0], size, parts[0][1], True, width=room)
        else:
            c.runs(x, c.y + 27, parts, size)
        for k, line in enumerate(rows):
            c.text(x, c.y + 59 + 31 * k, line, 25, SUB, width=room)
        c.y += h + 10

    ins = b.get("insight_card") or {}
    rows = [(n, ins[k]) for n, k in (("지정학", "geopolitics"), ("교역·환율", "trade_fx"), ("정책·생활", "policy_life")) if ins.get(k)]
    if rows:
        c.y += g - 10
        h = 64 + 36 * len(rows) + 12
        c.box(PAD, c.y, INNER, h, NAVY)
        c.pill(PAD + 22, c.y + 16, "오늘의 시사점", ORANGE)
        for k, (name, t) in enumerate(rows):
            y = c.y + 81 + 36 * k
            c.text(PAD + 24, y, name, 25, "#f0a584", True)
            c.text(PAD + 150, y, t, 27, WHITE, width=INNER - 172)
        c.y += h + 10
    c.y += 4
    c.foot("AI 예상이며 투자 권유가 아닙니다", "← 앞 장: 분야별 뉴스")
    return c


def _brief(page: dict, g: int, desc: bool) -> _Card:
    b = page["briefing"]
    c = _Card(page, 1, BLACK, "DAILY NEWS & INSIGHTS", "아침 브리핑 · 분야별 뉴스")
    if b.get("headlines"):  # 맨 위 한 줄 TODAY's issue
        c.d.rectangle([0, 118 * S, W * S, 190 * S - 1], ORANGE)
        w = _width("TODAY's issue", 26, True) + 26
        c.box(PAD, 134, w, 40, WHITE, r=10)
        c.text(PAD + w / 2, 154, "TODAY's issue", 26, ORANGE, True, "m")
        c.text(PAD + w + 16, 154, b["headlines"][0], 36, WHITE, True, width=INNER - w - 16)
        c.y = 190
    c.y += g

    pins, note = _pinned(b), (b.get("insight_card") or {}).get("air_tire")
    h = 56 + 35 * max(1, len(pins)) + (38 if note else 0) + 6
    c.box(PAD, c.y, INNER, h, PEACH, ORANGE, r=16, lw=3)
    c.pill(PAD + 20, c.y + 12, "★ 주요 뉴스", ORANGE, h=36)
    x, y = PAD + 172, c.y + 67
    room = W - PAD - 20 - x
    if not pins:
        c.text(PAD + 22, y, "오늘은 항공·타이어 뉴스가 없습니다", 28, INK, True)
        y += 35
    for name, it in pins:
        title = _title(it).removeprefix(name).lstrip(" ,·") or _title(it)  # 왼쪽 이름과 겹치면 뺀다
        c.text(PAD + 22, y, name, 25, ORANGE, True)
        c.text(x, y, title, 28, INK, True, width=room)
        left = room - _width(title, 28, True) - 16
        if it.get("kakao_desc") and _width(it["kakao_desc"], 24) <= left:  # 설명은 자리가 남을 때만
            c.text(x + room - left, y, it["kakao_desc"], 24, SUB)
        y += 35
    if note:
        c.d.line([(PAD + 22) * S, (y - 15) * S, (W - PAD - 22) * S, (y - 15) * S], PEACH_LINE, 2 * S)
        c.text(PAD + 22, y + 5, "시사점", 25, ORANGE, True)
        c.text(x, y + 5, note, 25, INK, True, width=room)
    c.y += h + g + 4

    found = {s["name"]: s for s in b["sections"] if s["items"]}
    rows = [(label, color, found[name]) for name, label, color in SECTIONS if name in found]
    x, room = PAD + 154, INNER - 154
    for i, (label, color, s) in enumerate(rows):
        it = s["items"][0]
        if i:
            c.d.line([PAD * S, c.y * S, (W - PAD) * S, c.y * S], LINE, 2 * S)
            c.y += g // 2 + 3
        c.pill(PAD, c.y, label, color, 24, 134, 40)
        c.text(x, c.y + 19, _title(it), 31, INK, True, width=room)
        c.y += 40
        if desc and it.get("kakao_desc"):
            c.text(x, c.y + 13, it["kakao_desc"], 25, SUB, width=room)
            c.y += 31
        if s.get("takeaway"):
            c.text(x, c.y + 13, f"→ {s['takeaway'].rstrip('.')}", 25, color, True, width=room)
            c.y += 31
        c.y += g // 2 + 2

    tags = [t for t in (b.get("market") or {}).get("check_points", []) if t][:3]
    if tags:
        c.d.line([PAD * S, c.y * S, (W - PAD) * S, c.y * S], INK, 3 * S)
        c.y += g // 2 + 4
        c.heading("오늘 놓치지 말 것")
        w = (INNER - 12 * (len(tags) - 1)) / len(tags)
        for i, t in enumerate(tags):
            c.pill(PAD + i * (w + 12), c.y, t, NAVY, 25, w, 46)
        c.y += 46 + 10
    c.foot("자세한 내용은 아래 버튼에서", "다음 장: 시장 지표 →")
    return c


def render(page: dict, path: Path) -> int:
    """1장. 분야별 뉴스를 저장하고 실제 높이(px)를 돌려준다."""
    for g, desc in [(g, True) for g in range(26, 5, -2)] + [(20, False), (10, False)]:
        card = _brief(page, g, desc)
        if card.y <= MAX_H:
            break
    return card.save(path)


def render_market(page: dict, path: Path) -> int:
    """2장. 오늘의 시장 지표 · 체크포인트를 저장하고 실제 높이(px)를 돌려준다."""
    for g, lines in [(g, 2) for g in range(26, 13, -2)] + [(g, 1) for g in range(26, 5, -2)] + [(8, 0)]:
        card = _outlook(page, g, lines)
        if card.y <= MAX_H:
            break
    return card.save(path)
