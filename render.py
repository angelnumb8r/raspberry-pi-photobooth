"""화면에 그릴 한 장의 이미지를 만든다 (창 방식과 분리된 순수 이미지 처리 코드).

테마: 모노크롬 테크. 검정·차콜·실버 + 가는 선 + 기계 로그 글자.
구조: 화면은 800x480 '기준 크기'로 그린 뒤 창 크기에 맞게 NEAREST(픽셀 그대로 확대)로 키운다.
카메라 사진만 확대된 위치에 따로 붙여서 부드럽게 보이게 한다. 카운트다운 숫자와 플래시는
확대된 화면 위에 직접 덮는다.

입력 좌표는 hit_test()가 같은 배치표(아래 BOX_*)로 해석한다 -> 그림과 터치 영역이 어긋나지 않는다.

Figma 디자인(초기, 선택, 인쇄 화면)의 이미지는 assets/ui/에 있다. 파일이 없으면 코드로 그린 예전 모양으로 대체된다.
위치 값은 Figma의 800x480 프레임 좌표를 그대로 옮긴 것이다.
"""
import math
import os
import random
import time

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

import config
from booth import EJECT_DEVELOP, EJECT_SLIDE, EJECT_TOTAL, State

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_PATH = os.path.join(HERE, "assets", "fonts", "PressStart2P-Regular.ttf")   # SIL OFL 1.1 (같은 폴더의 OFL.txt)
FONT_BITCOUNT = os.path.join(HERE, "assets", "fonts", "BitcountGridSingle.ttf")  # SIL OFL 1.1 (OFL_Bitcount.txt)
UI_DIR = os.path.join(HERE, "assets", "ui")

BASE_W, BASE_H = 800, 480
HEADER_H = 52

# ---- 색: 검정/차콜/실버 + 표시등용 색 몇 개 ----
BG = (12, 13, 15)
BG_DOT = (26, 28, 31)
PANEL = (22, 24, 27)
LINE = (66, 70, 76)
SILVER = (176, 183, 192)
TEXT = (228, 232, 237)
DIM = (112, 118, 127)
LED_OK = (110, 245, 170)
LED_BUSY = (255, 184, 64)
ERR = (255, 96, 96)

FILTER_ORDER = ["basic", "contrast", "cat", "sketch"]
FILTER_NAMES = {"basic": "BASIC", "contrast": "CONTRAST", "cat": "CAT", "sketch": "SKETCH"}

# ---- 배치표 (기준 800x480 좌표). 그리기와 터치가 같은 값을 쓴다 ----
PHOTO_BOX = (40, 64, 520, 424)                       # 480x360 (카메라 4:3)
BOX_CHIPS = {name: (548, 84 + i * 44, 784, 120 + i * 44) for i, name in enumerate(FILTER_ORDER)}
BOX_SHUTTER = (548, 292, 784, 352)
BOX_BACK_LIVE = (548, 364, 784, 404)
# 초기 화면 (Figma 01 Home)
POS_HOME = {"home_camera": (215, 76), "home_title": (190, 249), "home_subtitle": (346, 332), "btn_start": (210, 363)}
# 선택 화면 (Figma 02 Select mode)
BOX_CARD = {1: (32, 121, 388, 345), 4: (412, 121, 768, 345)}
BOX_SELECT_BTN = (210, 355, 590, 449)
POS_SELECT_TITLE = (32, 80)
# 인쇄 화면 (Figma 03 Print)
SLOT = (321, 102, 474, 152)                          # 배출구 판 이미지 자리
STRIP_TOP = 124                                      # 스트립이 나오는 구멍의 높이
STRIP_MAX = (160, 296)                               # 스트립이 그려지는 최대 크기

_fonts = {}


def _font(px, path=FONT_PATH):
    """픽셀 폰트는 8의 배수 크기에서 가장 선명하다. 폰트 파일이 없으면 기본 글꼴로 대체."""
    px = max(4, int(px))
    key = (path, px)
    if key not in _fonts:
        try:
            _fonts[key] = ImageFont.truetype(path, px)
        except OSError:
            _fonts[key] = ImageFont.load_default(px)
    return _fonts[key]


def _bfont(px):
    """Figma 디자인의 머리띠·로그 글꼴(Bitcount Grid Single). 없으면 기존 픽셀 폰트."""
    return _font(px, FONT_BITCOUNT if os.path.exists(FONT_BITCOUNT) else FONT_PATH)


_tcache = {}


def _btext(d, xy, s, px, fill, anchor="la"):
    """Bitcount 글자를 그린다. 이 글꼴은 그리는 데 시간이 걸려서(가변 글꼴), 같은 글자는 한 번 그린 이미지를 다시 쓴다."""
    key = (s, px, fill, anchor)
    if key not in _tcache:
        f = _bfont(px)
        l, t, r, b = f.getbbox(s, anchor=anchor)
        im = Image.new("RGBA", (max(1, r - l), max(1, b - t)), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((-l, -t), s, font=f, fill=fill, anchor=anchor)
        _tcache[key] = (im, l, t, r - l)
    im, l, t, w = _tcache[key]
    d._image.paste(im, (int(xy[0] + l), int(xy[1] + t)), im)
    return w


def _share_mode():
    return getattr(config, "OUTPUT_MODE", "share") == "share"


_qr_cache = {}


def _qr_version(text):
    """text를 담는 데 필요한 가장 작은 QR 버전(버전이 클수록 점이 많다)."""
    try:
        import qrcode
    except ImportError:
        return None
    q = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_L)
    q.add_data(text)
    q.make(fit=True)
    return q.version


def _qr(text, px, version=None):
    """text를 담은 QR 이미지(검정 점, 흰 바탕, 여백 포함)를 px 이하 크기로 만든다.

    점 하나를 정수 배로만 키운다. 소수 배로 키우면 점 크기가 들쭉날쭉해져 휴대폰이 잘 읽지 못한다.
    version을 주면 그 버전(점 개수)으로 만든다. 두 QR의 버전을 같게 하면 크기도 같아진다.
    """
    key = (text, px, version)
    if key not in _qr_cache:
        try:
            import qrcode
        except ImportError:
            _qr_cache[key] = None
            return None
        q = qrcode.QRCode(version=version, border=2, box_size=1,
                          error_correction=qrcode.constants.ERROR_CORRECT_L)   # L: 점 수가 적어 같은 크기에서 점이 커진다(화면 표시라 손상 걱정이 적음)
        q.add_data(text)
        q.make(fit=version is None)
        im = q.make_image(fill_color="black", back_color="white").convert("RGB")
        k = max(1, px // im.width)
        _qr_cache[key] = im.resize((im.width * k, im.height * k), Image.NEAREST)
    return _qr_cache[key]


SHARE_X = 664                                             # 오른쪽 열 가운데: 1. 와이파이 -> 2. 사진 QR을 위에서 아래로
SHARE_QR_PX = 135                                         # 두 QR의 크기 (같은 버전이므로 같은 크기로 그려진다)


def _draw_share_steps(d, frame, ready):
    """완료 화면 오른쪽 열에 휴대폰으로 사진을 받는 순서를 위에서 아래로 보여 준다.

    1. 와이파이 QR (설정이 있을 때만) -> 2. 사진 QR (저장이 끝나면 나타남) -> 삭제 안내.
    와이파이는 배출 연출 중에도 보여서, 스트립이 나오는 동안 미리 연결할 수 있다.
    """
    from share import wifi_qr_text
    wifi_text = wifi_qr_text()
    # 와이파이 QR과 사진 QR을 같은 버전(같은 점 개수)으로 만들어 크기를 맞춘다.
    # 사진 주소가 아직 없을 때도 같은 길이의 주소로 버전을 정해 두어, 저장 전후로 크기가 바뀌지 않게 한다.
    url = frame.share_url or "http://000.000.000.000:00000/p/XXXXXXXX"
    versions = [v for v in (_qr_version(url), _qr_version(wifi_text) if wifi_text else None) if v]
    version = max(versions) if versions else None
    wifi = _qr(wifi_text, SHARE_QR_PX, version) if wifi_text else None
    y = 74 if wifi is not None else 120
    if wifi is not None:
        _btext(d, (SHARE_X, y), "1. CONNECT WIFI", 15, SILVER, "mm")
        d._image.paste(wifi, (SHARE_X - wifi.width // 2, y + 12))
        y += 12 + wifi.width + 22
    _btext(d, (SHARE_X, y), "2. SCAN TO SAVE" if wifi is not None else "SCAN TO SAVE", 15, SILVER, "mm")
    photo = _qr(frame.share_url, SHARE_QR_PX, version) if (ready and frame.share_url) else None
    ref = wifi if wifi is not None else _qr(url, SHARE_QR_PX, version)
    box = ref.width if ref is not None else SHARE_QR_PX
    top = y + 12
    if photo is not None:
        d._image.paste(photo, (SHARE_X - photo.width // 2, top))
        box = photo.width
    else:                                                 # 저장 중: 같은 크기의 빈 칸으로 자리만 잡아 둔다
        d.rectangle((SHARE_X - box // 2, top, SHARE_X + box // 2, top + box), outline=LINE, width=2)
        _btext(d, (SHARE_X, top + box // 2), "SAVING", 15, DIM, "mm")
    return top + box                                      # 다음 글자를 놓을 높이


_ui = {}


def _asset(name):
    """assets/ui/<name>.png를 한 번만 읽어 둔다. 없으면 None."""
    if name not in _ui:
        try:
            _ui[name] = Image.open(os.path.join(UI_DIR, name + ".png")).convert("RGBA")
        except OSError:
            _ui[name] = None
    return _ui[name]


def _paste(d, name, xy):
    """이미지를 투명도 그대로 붙인다. 파일이 없으면 False를 돌려줘서 코드 그림으로 대체하게 한다."""
    im = _asset(name)
    if im is None:
        return False
    d._image.paste(im, xy, im)
    return True


def _inside(box, x, y):
    return box[0] <= x < box[2] and box[1] <= y < box[3]


def hit_test(x, y, size, state):
    """창 안의 눌린 위치(x, y) -> booth.handle()에 넘길 동작 또는 None."""
    w, h = size
    scale = min(w / BASE_W, h / BASE_H)
    ox, oy = (w - BASE_W * scale) / 2, (h - BASE_H * scale) / 2
    bx, by = (x - ox) / scale, (y - oy) / scale
    if state is State.HOME or state is State.DONE:
        return ("primary",)
    if state is State.SELECT:
        for mode, box in BOX_CARD.items():
            if _inside(box, bx, by):
                return ("mode", mode)
        if _inside(BOX_SELECT_BTN, bx, by):
            return ("primary",)
    if state is State.LIVE:
        for name, box in BOX_CHIPS.items():
            if _inside(box, bx, by):
                return ("filter", name)
        if _inside(BOX_SHUTTER, bx, by):
            return ("primary",)
        if _inside(BOX_BACK_LIVE, bx, by):
            return ("back",)
    return None


# ---------------------------------------------------------------- 정적 배경 (한 번만 그림)
_bg_cache = {}


def _background():
    if "bg" not in _bg_cache:
        img = Image.new("RGB", (BASE_W, BASE_H), BG)
        d = ImageDraw.Draw(img)
        for gx in range(0, BASE_W, 20):                     # 희미한 점 격자
            for gy in range(0, BASE_H, 20):
                d.point((gx, gy), fill=BG_DOT)
        d.rectangle((0, 0, BASE_W, HEADER_H), fill=PANEL)
        d.rectangle((0, HEADER_H - 2, BASE_W, HEADER_H - 1), fill=LINE)
        _bg_cache["bg"] = img
    return _bg_cache["bg"].copy()


# ---------------------------------------------------------------- 그림 도구
def _text(d, xy, s, px=8, fill=TEXT, anchor="la"):
    d.text(xy, s, font=_font(px), fill=fill, anchor=anchor)


def _brackets(d, box, color=SILVER, n=14):
    x0, y0, x1, y1 = box
    for (cx, cy, dx, dy) in ((x0, y0, 1, 1), (x1 - 1, y0, -1, 1), (x0, y1 - 1, 1, -1), (x1 - 1, y1 - 1, -1, -1)):
        d.line((cx, cy, cx + dx * n, cy), fill=color, width=2)
        d.line((cx, cy, cx, cy + dy * n), fill=color, width=2)


def _button(d, box, label, active=False, px=8):
    x0, y0, x1, y1 = box
    if active:
        d.rectangle(box, fill=SILVER)
        _text(d, ((x0 + x1) // 2, (y0 + y1) // 2), label, px, BG, "mm")
    else:
        d.rectangle(box, fill=PANEL, outline=LINE, width=2)
        _text(d, ((x0 + x1) // 2, (y0 + y1) // 2), label, px, TEXT, "mm")


def _led(d, cx, cy, color, on=True):
    d.rectangle((cx - 6, cy - 6, cx + 6, cy + 6), outline=LINE, width=2, fill=PANEL)
    if on:
        d.rectangle((cx - 3, cy - 3, cx + 3, cy + 3), fill=color)


def _camera_icon(d, cx, cy, s=1.0, color=SILVER):
    w, h = int(120 * s), int(80 * s)
    d.rectangle((cx - w // 2, cy - h // 2, cx + w // 2, cy + h // 2), outline=color, width=3)
    d.rectangle((cx - int(24 * s), cy - h // 2 - int(12 * s), cx + int(24 * s), cy - h // 2), outline=color, width=3)
    r = int(24 * s)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=color, width=3)
    r2 = int(10 * s)
    d.ellipse((cx - r2, cy - r2, cx + r2, cy + r2), fill=color)


def _blink(t, hz=2.0):
    return int(t * hz * 2) % 2 == 0


# ---- 배경 별: 천천히 떠다니며 반짝인다 (☆ 글자는 폰트에 없어서 픽셀 도형으로 직접 그린다) ----
STAR_COUNT = 30
STAR_AREA = (0, HEADER_H + 8, BASE_W, 432)                     # 머리띠와 아래 로그 글자 줄은 피한다
STAR_SHAPE = ("...#...",
              "..#.#..",
              "###.###",
              ".#...#.",
              "..#.#..",
              ".#...#.",
              "#.....#")                              # ☆ 7x7 픽셀 (속이 빈 별)
_rnd = random.Random(7)
_STARS = [dict(x=_rnd.uniform(0, BASE_W), y=_rnd.uniform(0, STAR_AREA[3] - STAR_AREA[1]),
               vx=_rnd.uniform(3, 10), vy=_rnd.uniform(1, 6), ph=_rnd.random(), hz=_rnd.uniform(0.25, 0.7),
               kind=("star" if i < 9 else "plus" if i < 20 else "dot")) for i in range(STAR_COUNT)]


def _mix(a, b, k):
    return tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3))


def _draw_stars(d, clock):
    """별마다 속도와 반짝임 주기가 달라 규칙이 눈에 띄지 않는다.
    ☆ 모양은 밝아질 때만 나타나고 어두워지면 작은 점으로 줄어든다."""
    h = STAR_AREA[3] - STAR_AREA[1]
    for st in _STARS:
        x = int((st["x"] + clock * st["vx"]) % BASE_W)
        y = int(STAR_AREA[1] + (st["y"] + clock * st["vy"]) % h)
        k = 0.5 + 0.5 * math.sin(2 * math.pi * (clock * st["hz"] + st["ph"]))     # 0~1
        color = _mix(LINE, TEXT, k)
        if st["kind"] == "star" and k > 0.45:
            for ry, row in enumerate(STAR_SHAPE):
                for rx, ch in enumerate(row):
                    if ch == "#":
                        d.point((x + rx - 3, y + ry - 3), fill=color)
        elif st["kind"] != "dot" and k > 0.4:
            for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
                d.point((x + dx, y + dy), fill=color)
        else:
            d.point((x, y), fill=color)


HEADER_TITLE = {State.HOME: "@Raspberry-Pi team", State.SELECT: "PHOTOBOOTH // SELECT MODE",
                State.LIVE: "PHOTOBOOTH // LIVE", State.COUNTDOWN: "PHOTOBOOTH // SHOOT",
                State.FLASH: "PHOTOBOOTH // SHOOT", State.INTERVAL: "PHOTOBOOTH // SHOOT",
                State.EJECT: "PHOTOBOOTH // PRINT ...", State.DONE: "PHOTOBOOTH // PRINT ..."}
SHARE_TITLE = "PHOTOBOOTH // SAVE ..."                 # QR 공유 모드에서 배출·완료 화면 제목


def _header(d, frame):
    """머리띠: 왼쪽은 화면 제목, 오른쪽은 장치 상태(초기 화면에는 없음). Figma Header 컴포넌트와 같은 배치."""
    cy = HEADER_H // 2 - 1
    title = HEADER_TITLE.get(frame.state, "PHOTOBOOTH")
    if _share_mode() and frame.state in (State.EJECT, State.DONE):
        title = SHARE_TITLE
    _btext(d, (24, cy), title, 30, TEXT, "lm")
    if frame.state is State.HOME:
        return
    dev = frame.devices or {}
    items = (("CAM", dev.get("camera_ok")), ("HAND", dev.get("hand_ok")), ("QR" if _share_mode() else "PRN", dev.get("printer_ok")))
    x = BASE_W - 24
    for name, ok in reversed(items):
        label = f"{name}:{'OK' if ok else ('VIRT' if name == 'PRN' else 'OFF')}"
        x -= _btext(d, (x, cy), label, 15, SILVER if ok else DIM, "rm") + 8


def _footer(d, frame, lines):
    """아래쪽 기계 로그. 알림이 있으면 빨간 글자로 바꿔 보여 준다."""
    if frame.notice:
        text = frame.notice if len(frame.notice) <= 56 else frame.notice[:55] + "~"
        _text(d, (16, 452), "! " + text, 8, ERR)
        return
    for i, line in enumerate(lines[-2:]):
        _text(d, (16, 440 + i * 16), "> " + line, 8, DIM if i == 0 and len(lines) > 1 else SILVER)


# ---------------------------------------------------------------- 화면별
def _draw_home(d, frame, t):
    """Figma 01 Home: 카메라 사진, 제목, 부제, touch to start 버튼. 파일이 없는 요소만 코드로 그린다."""
    if not _paste(d, "home_camera", POS_HOME["home_camera"]):
        _camera_icon(d, 400, 150, 1.3)
    if not _paste(d, "home_title", POS_HOME["home_title"]):
        _text(d, (400, 285), "PHOTOBOOTH", 48, TEXT, "mm")
    if not _paste(d, "home_subtitle", POS_HOME["home_subtitle"]):
        _text(d, (400, 340), "MAKE YOUR PHOTO", 8, SILVER, "mm")
    if not _paste(d, "btn_start", POS_HOME["btn_start"]):
        _button(d, (210, 371, 590, 447), "TOUCH TO START", px=16)
    if frame.notice:
        _footer(d, frame, [])


def _strip_icon(d, box, n, active):
    x0, y0, x1, y1 = box
    color = TEXT if active else SILVER
    if n == 1:
        d.rectangle((x0 + 20, y0 + 6, x1 - 20, y1 - 6), outline=color, width=3)
        return
    cell = (y1 - y0 - 3 * 6) // 4
    for i in range(4):
        top = y0 + i * (cell + 6)
        d.rectangle((x0 + 28, top, x1 - 28, top + cell), outline=color, width=3)


def _draw_select(d, frame, t):
    """Figma 02 Select mode: 카드를 눌러 고르고(테두리 강조), select 버튼으로 넘어간다."""
    if not _paste(d, "select_title", POS_SELECT_TITLE):
        _text(d, (32, 96), "PLEASE CHOOSE PHOTO TYPE", 16, TEXT, "lm")
    labels = {1: "1 PHOTO", 4: "4 PHOTO"}
    for mode, box in BOX_CARD.items():
        active = frame.mode == mode
        if not _paste(d, f"card_{mode}cut", box[:2]):
            d.rectangle(box, fill=PANEL, outline=LINE, width=2)
            _strip_icon(d, (box[0] + 110, box[1] + 30, box[2] - 110, box[1] + 130), mode, active)
            _text(d, ((box[0] + box[2]) // 2, box[1] + 180), labels[mode], 16, TEXT, "mm")
        if active:                                       # 고른 카드: 밝은 테두리 + 모서리 꺾쇠
            d.rectangle(box, outline=SILVER, width=2)
            _brackets(d, (box[0] - 4, box[1] - 4, box[2] + 4, box[3] + 4), TEXT, 16)
    if not _paste(d, "btn_select", BOX_SELECT_BTN[:2]):
        _button(d, (BOX_SELECT_BTN[0], BOX_SELECT_BTN[1] + 8, BOX_SELECT_BTN[2], BOX_SELECT_BTN[3] - 8), "SELECT", px=16)
    if frame.notice:
        _footer(d, frame, [])


def _draw_right_live(d, frame):
    _text(d, (548, 66), "FILTER", 8, DIM)
    for name, box in BOX_CHIPS.items():
        _button(d, box, FILTER_NAMES[name], active=(frame.filter_name == name))
    _text(d, (548, 268), f"MODE {frame.mode} CUT", 8, SILVER)
    d.rectangle(BOX_SHUTTER, fill=TEXT)
    cx, cy = BOX_SHUTTER[0] + 40, (BOX_SHUTTER[1] + BOX_SHUTTER[3]) // 2
    d.ellipse((cx - 14, cy - 14, cx + 14, cy + 14), outline=BG, width=3)
    d.ellipse((cx - 6, cy - 6, cx + 6, cy + 6), fill=BG)
    _text(d, (cx + 36, cy), "SHUTTER", 16, BG, "lm")
    _button(d, BOX_BACK_LIVE, "BACK")


def _draw_right_shooting(d, frame):
    _text(d, (548, 66), "SHOT", 8, DIM)
    _text(d, (548, 84), f"{min(frame.shots_done + (1 if frame.state in (State.COUNTDOWN, State.FLASH) else 0), frame.mode)}/{frame.mode}",
          24, TEXT)
    _text(d, (548, 130), FILTER_NAMES.get(frame.filter_name, frame.filter_name.upper()), 8, SILVER)
    cols = 2
    tw, th = 112, 84
    for i in range(frame.mode):
        x = 548 + (i % cols) * (tw + 12)
        y = 156 + (i // cols) * (th + 12)
        d.rectangle((x, y, x + tw, y + th), fill=PANEL, outline=LINE, width=2)
        if i < len(frame.thumbs):
            th_img = frame.thumbs[i].convert("RGB")
            fitted = ImageOps.contain(th_img, (tw - 4, th - 4))
            yield_box = (x + 2 + (tw - 4 - fitted.width) // 2, y + 2 + (th - 4 - fitted.height) // 2)
            d._image.paste(fitted, yield_box)
        else:
            _text(d, (x + tw // 2, y + th // 2), str(i + 1), 16, DIM, "mm")


def _draw_shooting_frame(d, frame, t):
    d.rectangle(PHOTO_BOX, fill=PANEL, outline=LINE, width=2)
    _brackets(d, PHOTO_BOX, SILVER)
    if frame.image is None:
        _text(d, ((PHOTO_BOX[0] + PHOTO_BOX[2]) // 2, (PHOTO_BOX[1] + PHOTO_BOX[3]) // 2), "NO CAMERA", 24, DIM, "mm")


def _live_log(frame):
    return ["CAM STREAM " + ("OK" if (frame.devices or {}).get("camera_ok") else "VIRTUAL"),
            f"FILTER: {FILTER_NAMES.get(frame.filter_name, '?')}  MODE: {frame.mode} CUT"]


# ---------------------------------------------------------------- 배출 연출
def _spring(t):
    """감쇠 스프링: 0에서 시작해 한 번 15% 정도 지나쳤다가 1에 안착한다."""
    if t <= 0:
        return 0.0
    return 1.0 - math.exp(-4.0 * t) * math.cos(7.0 * t)


_strip_cache = {}


def _strip_steps(strip):
    """스트립을 '현상' 단계(하얗고 흐림 -> 선명) 6장으로 미리 만들어 둔다. 프레임마다 필터를 돌리지 않기 위해서다."""
    key = id(strip)
    if _strip_cache.get("key") != key:
        base = ImageOps.contain(strip.convert("RGB"), STRIP_MAX, Image.LANCZOS)
        steps = []
        for white, blur in ((0.95, 5), (0.8, 4), (0.6, 3), (0.35, 2), (0.15, 1), (0.0, 0)):
            im = base
            if blur:
                im = im.filter(ImageFilter.GaussianBlur(blur))
            if white:
                im = Image.blend(im, Image.new("RGB", im.size, (255, 255, 255)), white)
            steps.append(im)
        _strip_cache.update(key=key, steps=steps, ref=strip)   # ref: id 재사용을 막으려고 객체를 붙잡아 둔다
    return _strip_cache["steps"]


def _draw_eject(d, frame, t):
    """배출구에서 스트립이 튕기며 나오고, 하얗게 흐린 상태에서 선명해지며, 끝나면 표시등이 켜진다."""
    done = frame.state is State.DONE
    tt = EJECT_TOTAL if done else t
    steps = _strip_steps(frame.strip) if frame.strip is not None else None
    if not _paste(d, "slot", SLOT[:2]):                      # Figma 03 Print의 배출구 판
        d.rectangle(SLOT, fill=PANEL, outline=SILVER, width=2)
        d.rectangle((SLOT[0] + 10, STRIP_TOP - 3, SLOT[2] - 10, STRIP_TOP), fill=BG)

    if steps:
        dev_p = 1.0 if done else min(1.0, max(0.0, (tt - 0.5) / EJECT_DEVELOP))
        img = steps[min(len(steps) - 1, int(dev_p * len(steps)))]
        slide = 1.0 if done else _spring(min(tt, EJECT_SLIDE + 0.5))
        h = img.height
        bottom = STRIP_TOP + h * slide                       # 맨 아래 끝(먼저 나오는 쪽)의 위치
        x = (SLOT[0] + SLOT[2]) // 2 - img.width // 2
        top = bottom - h
        clip_y = STRIP_TOP                                   # 배출구 아래쪽만 보이게 자른다
        crop_from = max(0, int(clip_y - top))
        if crop_from < h:
            d._image.paste(img.crop((0, crop_from, img.width, h)), (x, int(top) + crop_from))
        d.rectangle((x - 2, clip_y - 2, x + img.width + 1, clip_y - 1), fill=LINE)

    # 빛 입자: 배출 직후와 완료 순간에 한 번씩 튄다
    for t0 in (0.15, EJECT_SLIDE + EJECT_DEVELOP):
        age = tt - t0
        if 0 <= age < 0.7:
            rnd = random.Random(int(t0 * 100))
            for _ in range(14):
                ang = rnd.uniform(math.pi * 0.05, math.pi * 0.95)
                sp = rnd.uniform(60, 190)
                px = 400 + rnd.uniform(-130, 130) + math.cos(ang) * sp * age * (1 if rnd.random() < .5 else -1)
                py = SLOT[3] - 10 + math.sin(ang) * sp * age + 140 * age * age
                if py < BASE_H - 40:
                    c = TEXT if age < 0.35 else SILVER
                    d.rectangle((px, py, px + 2, py + 2), fill=c)

    # 왼쪽: 기계 로그 (Figma print_log: x=32, 줄 간격 28, 세로 가운데) / 오른쪽: 표시등 (Figma led_ready)
    share = _share_mode()
    log = [("SAVE PHOTO" if share else "PRINT JOB START", 0.0), ("EJECT STRIP", 0.6),
           ("COMPLETE", EJECT_SLIDE + EJECT_DEVELOP)]
    for i, (line, at) in enumerate(log):
        if tt >= at:
            _btext(d, (32, 225 + i * 28), "> " + line, 15, SILVER, "lm")
    complete = done or tt >= EJECT_SLIDE + EJECT_DEVELOP
    # 표시등: 프린터 모드는 Figma대로 오른쪽, 공유 모드는 오른쪽 열을 QR 순서에 쓰므로 왼쪽 로그 아래
    lx, ly = (32, 330) if share else (617, 253)
    if complete:
        d.rectangle((lx, ly - 4, lx + 7, ly + 3), fill=LED_OK)
        _btext(d, (lx + 20, ly), "READY", 25, TEXT, "lm")
    else:
        if _blink(tt, 4.0):
            d.rectangle((lx, ly - 4, lx + 7, ly + 3), fill=LED_BUSY)
        _btext(d, (lx + 20, ly), "SAVING" if share else "PRINTING", 25, TEXT, "lm")
    if share:
        bottom = _draw_share_steps(d, frame, complete)
        if done:
            if frame.share_url:
                minutes = max(1, getattr(config, "SHARE_KEEP_SECONDS", 600) // 60)
                _btext(d, (SHARE_X, bottom + 22), f"DELETED IN {minutes} MIN", 15, DIM, "mm")
            if _blink(t, 1.0):
                _btext(d, (SHARE_X, bottom + 46), "TOUCH TO FINISH", 15, DIM, "mm")


def _draw_done(d, frame, t):
    _draw_eject(d, frame, t)
    if _share_mode():                                     # 안내 글자는 _draw_share_steps 아래에 이미 그렸다
        return
    _btext(d, (664, 300), "TAKE YOUR PHOTO", 15, SILVER, "mm")
    if _blink(t, 1.0):
        _btext(d, (664, 326), "TOUCH TO FINISH", 15, DIM, "mm")


# ---------------------------------------------------------------- 합치기
def _base(frame, t, clock=0.0):
    img = _background()
    d = ImageDraw.Draw(img)
    s = frame.state
    _draw_stars(d, clock)                  # 배경 -> 별 -> 그 위에 패널/글자 순서로 그린다
    _header(d, frame)

    if s is State.HOME:
        _draw_home(d, frame, t)
    elif s is State.SELECT:
        _draw_select(d, frame, t)
    elif s is State.LIVE:
        _draw_shooting_frame(d, frame, t)
        _draw_right_live(d, frame)
        _footer(d, frame, _live_log(frame))
    elif s in (State.COUNTDOWN, State.FLASH, State.INTERVAL):
        _draw_shooting_frame(d, frame, t)
        _draw_right_shooting(d, frame)
        log = {State.COUNTDOWN: ["SHUTTER ARMED", "T-MINUS " + f"{max(0, math.ceil(frame.remaining))}"],
               State.FLASH: ["SHUTTER CLICK", "CAPTURE"],
               State.INTERVAL: ["SHUTTER CLICK", "GET READY"]}[s]
        _footer(d, frame, log)
    elif s is State.EJECT:
        _draw_eject(d, frame, t)
        _footer(d, frame, [])                                # 알림(오류)이 있을 때만 표시
    elif s is State.DONE:
        _draw_done(d, frame, t)
        _footer(d, frame, [])
    return img


def render(frame, size, t=None):
    """booth.Frame -> 화면 크기(size)에 맞춘 PIL 이미지. t는 깜빡임용 시간(초)이며, 상태별 연출은 frame.t를 쓴다."""
    clock = time.monotonic() if t is None else t
    anim_t = frame.t
    base = _base(frame, anim_t if frame.state in (State.EJECT, State.DONE) else clock, clock)

    w, h = size
    scale = min(w / BASE_W, h / BASE_H)
    tw, th = max(1, int(BASE_W * scale)), max(1, int(BASE_H * scale))
    ox, oy = (w - tw) // 2, (h - th) // 2
    canvas = Image.new("RGB", (w, h), BG)
    cd = ImageDraw.Draw(canvas)
    cd.rectangle((0, 0, w, oy + int(HEADER_H * scale)), fill=PANEL)            # 비율이 달라도 머리띠는 끝까지
    canvas.paste(base.resize((tw, th), Image.NEAREST), (ox, oy))

    if frame.image is not None and frame.state in (State.LIVE, State.COUNTDOWN, State.FLASH, State.INTERVAL):
        bx0, by0, bx1, by1 = PHOTO_BOX
        box = (ox + int((bx0 + 2) * scale), oy + int((by0 + 2) * scale), ox + int((bx1 - 2) * scale), oy + int((by1 - 2) * scale))
        bw, bh = box[2] - box[0], box[3] - box[1]
        fitted = ImageOps.contain(frame.image.convert("RGB"), (bw, bh), Image.BILINEAR)
        canvas.paste(fitted, (box[0] + (bw - fitted.width) // 2, box[1] + (bh - fitted.height) // 2))
        pbox = (box[0], box[1], box[2], box[3])

        if frame.state is State.COUNTDOWN and frame.remaining > 0:
            n = math.ceil(frame.remaining)
            p = min(1.0, max(0.0, 1.0 - (frame.remaining - (n - 1))))          # 이 숫자가 뜬 뒤 지난 비율 0~1
            sc = 1.4 - 0.8 * p
            alpha = int(255 * (1.0 - 0.85 * p))
            layer = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
            ld, fnt = ImageDraw.Draw(layer), _font(144 * scale * sc)
            off = max(2, int(5 * scale))
            ld.text((bw // 2 + off, bh // 2 + off), str(n), font=fnt, fill=BG + (alpha,), anchor="mm")   # 그림자
            ld.text((bw // 2, bh // 2), str(n), font=fnt, fill=TEXT + (alpha,), anchor="mm")
            canvas.paste(layer, (box[0], box[1]), layer)

        flash = 0.0
        if frame.state is State.FLASH:
            flash = 0.85
        elif frame.state is State.INTERVAL and frame.t < 0.3:
            flash = 0.5 * (1.0 - frame.t / 0.3)
        if flash > 0:
            white = Image.new("RGB", (pbox[2] - pbox[0], pbox[3] - pbox[1]), (255, 255, 255))
            region = canvas.crop(pbox)
            canvas.paste(Image.blend(region, white, flash), (pbox[0], pbox[1]))
    return canvas
