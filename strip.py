"""찍은 사진들을 감열 프린터용 세로 스트립 한 장으로 합친다 (1컷이면 한 장짜리).

세로로 이어 붙이는 이유: 감열 프린터 용지는 폭이 고정(58mm)이고 길이는 자유라서,
포토부스의 '4컷 스트립' 형태가 용지에 그대로 맞는다.
사진 한 장씩 인쇄용 흑백 점 이미지로 바꾼 뒤(image_utils.to_printable) 흰 종이 위에 차례로 붙인다.

필름 프레임 이미지(assets/frames/frame_1cut.png, frame_4cut.png)가 있으면 그 투명한 창 자리에 사진을 넣고
프레임을 위에 덮는다. 파일이 없으면 예전처럼 흰 종이 위에 사진만 붙인다.
"""
import os
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

import config
from image_utils import to_printable

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_PATH = os.path.join(HERE, "assets", "fonts", "PressStart2P-Regular.ttf")
FRAME_DIR = os.path.join(HERE, "assets", "frames")

MARGIN = 16          # 종이 가장자리 여백(점)
GAP = 12             # 사진 사이 간격
FOOTER = 64          # 아래쪽 글자 영역 높이
RATIO = (4, 3)       # 사진 한 칸의 가로:세로


def _font(px):
    try:
        return ImageFont.truetype(FONT_PATH, px)
    except OSError:
        return ImageFont.load_default(px)


_frames = {}


def _load_frame(n, width):
    """컷 수(n)에 맞는 필름 프레임을 프린터 폭으로 맞춰 읽는다. 없으면 None."""
    key = (n, width)
    if key not in _frames:
        try:
            fr = Image.open(os.path.join(FRAME_DIR, f"frame_{n}cut.png")).convert("RGBA")
        except OSError:
            _frames[key] = None
            return None
        if fr.width != width:
            fr = fr.resize((width, round(fr.height * width / fr.width)), Image.NEAREST)
        _frames[key] = fr
    return _frames[key]


def frame_windows(frame):
    """프레임의 투명한 창(사진 자리)을 위에서부터 찾아 (x0, y0, x1, y1) 목록으로 돌려준다.

    창들은 세로로 떨어져 있으므로, 투명한 점이 있는 줄을 연속 구간으로 묶으면 창 하나가 된다.
    """
    clear = np.array(frame.getchannel("A")) == 0
    rows = np.where(clear.any(axis=1))[0]
    if len(rows) == 0:
        return []
    groups, start = [], rows[0]
    for prev, cur in zip(rows[:-1], rows[1:]):
        if cur != prev + 1:
            groups.append((start, prev))
            start = cur
    groups.append((start, rows[-1]))
    boxes = []
    for y0, y1 in groups:
        cols = np.where(clear[y0:y1 + 1].any(axis=0))[0]
        boxes.append((int(cols[0]), int(y0), int(cols[-1]) + 1, int(y1) + 1))
    return boxes


def _footer(paper, top, n, stamp):
    width = paper.width
    d = ImageDraw.Draw(paper)
    if paper.mode != "1":                                        # 컬러 스트립이면 흰 바탕에 검은 글자
        d.rectangle((0, top, width, paper.height), fill="white")
    d.line((MARGIN, top + 6, width - MARGIN, top + 6), fill=0, width=2)
    d.text((MARGIN, top + 20), "PHOTOBOOTH", font=_font(16), fill=0)
    d.text((MARGIN, top + 44), stamp or time.strftime("%Y.%m.%d"), font=_font(8), fill=0)
    d.text((width - MARGIN, top + 44), f"{n} CUT", font=_font(8), fill=0, anchor="ra")


def _compose_with_frame(photos, frame, stamp, color=False):
    """프레임의 창마다 사진을 넣고, 그 위에 프레임(검정·흰 점)을 덮는다.

    color=False: 감열 프린터용 1비트 / color=True: QR 공유용 컬러(사진은 원래 색 그대로)
    """
    n = len(photos)
    paper = Image.new("RGB" if color else "1", (frame.width, frame.height + FOOTER), "white" if color else 1)
    for photo, (x0, y0, x1, y1) in zip(photos, frame_windows(frame)):
        fitted = ImageOps.fit(photo.convert("RGB"), (x1 - x0, y1 - y0), Image.LANCZOS)
        paper.paste(fitted if color else to_printable(fitted, x1 - x0), (x0, y0))
    ink = frame.convert("L").point(lambda v: 255 if v >= 128 else 0).convert("1")   # 프레임은 흑백 두 색
    mask = frame.getchannel("A").point(lambda a: 255 if a else 0)                   # 창(투명) 부분은 덮지 않음
    paper.paste(ink.convert(paper.mode), (0, 0), mask)
    _footer(paper, frame.height, n, stamp)
    return paper


def compose_strip(photos, width=None, stamp=None, color=False):
    """photos: PIL 이미지 목록(1장 또는 4장). 프린터 폭에 맞춘 1비트 이미지(color=True면 컬러)를 반환한다."""
    width = width or config.PRINT_WIDTH
    frame = _load_frame(len(photos), width)
    if frame is not None and len(frame_windows(frame)) == len(photos):
        return _compose_with_frame(photos, frame, stamp, color)
    inner = width - 2 * MARGIN
    cell_h = inner * RATIO[1] // RATIO[0]
    n = len(photos)
    height = MARGIN + n * cell_h + (n - 1) * GAP + FOOTER
    paper = Image.new("1", (width, height), 1)                    # 1 = 흰색(인쇄 안 함)

    y = MARGIN
    for photo in photos:
        fitted = ImageOps.fit(photo.convert("RGB"), (inner, cell_h), Image.LANCZOS)   # 비율이 달라도 칸에 맞게 자름
        paper.paste(to_printable(fitted, inner), (MARGIN, y))
        y += cell_h + GAP

    _footer(paper, height - FOOTER, n, stamp)
    return paper
