"""OpenCV 창으로 띄우는 실행 파일 (main.py의 Tkinter 대신).

구형 Tk(8.5)에서 창이 비어 보일 때 쓴다. 동작 순서(booth.py)와 화면 그리기(render.py)는 그대로이고
'창을 띄우고 터치/키를 받는 부분'만 다르다.

  python main_cv.py               창 모드
  python main_cv.py --fullscreen  전체화면

터치(마우스 클릭): 화면의 버튼을 누른다.
키보드: SPACE 시작/다음, 1~4 필터, 1/4 이외 모드는 화면에서 선택, b 뒤로, ESC 또는 q 종료
        (키는 창을 한 번 클릭해 포커스를 준 뒤 눌러야 한다)
"""
import argparse

import cv2
import numpy as np

import config
from booth import Booth
from button import Button
from camera import Camera
from filters import FilterBank
from hand_gesture import HandGesture
from share import make_output
from render import FILTER_ORDER, hit_test, render

WINDOW = "Photobooth"
SIZE = (800, 480)


def screen_size():
    """모니터 해상도. 전체화면에서는 창 크기 대신 이 값으로 그린다.

    왜 창 크기를 믿지 않는가: 라즈베리파이에서 전체화면으로 바꾼 직후에는 창 크기가 실제 화면과 다르게
    읽혀서, 가로로 긴 이미지를 그리고 위아래가 빈 배경으로 남는 문제가 있었다.
    config.SCREEN_SIZE에 적어 두면 그 값을 쓰고, 없으면 Tk로 화면 크기를 읽는다.
    """
    size = getattr(config, "SCREEN_SIZE", None)
    if size:
        return tuple(size)
    try:
        import tkinter
        root = tkinter.Tk()
        root.withdraw()
        size = (root.winfo_screenwidth(), root.winfo_screenheight())
        root.destroy()
        if size[0] > 0 and size[1] > 0:
            return size
    except Exception:
        pass
    return SIZE


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fullscreen", action="store_true")
    args = parser.parse_args()

    camera, button, printer = Camera(), Button(), make_output()
    gesture, filters = HandGesture(), FilterBank()
    booth = Booth(camera, button, printer, gesture, filters)

    print(f"camera : {getattr(camera, 'label', 'camera') if camera.is_real else 'FAKE (no camera)'}")
    print(f"button : {'GPIO' if button.available else 'keyboard SPACE / touch only'}")
    if hasattr(printer, "last_url"):
        print(f"share  : {'http://' + printer.host + ':' + str(printer.port) if printer.is_real else printer.error}")
    else:
        print(f"printer: {'USB thermal printer' if printer.is_real else 'VIRTUAL (saves PNG to output/)'}")
    print(f"hand   : {'ON' if gesture.available else 'OFF (' + str(gesture.error)[:80] + ')'}")

    shown = {"size": SIZE, "state": booth.state}

    def on_mouse(event, x, y, flags, param):
        if event != cv2.EVENT_LBUTTONDOWN:
            return
        action = hit_test(x, y, shown["size"], shown["state"])
        if action:
            booth.handle(action)

    # FREERATIO: 이미지 비율이 화면과 조금 달라도 남는 부분을 빈 배경으로 두지 않고 화면을 꽉 채운다
    # GUI_NORMAL: 창 위쪽 도구 막대를 없앤다 (Qt 환경)
    fixed_size = screen_size() if args.fullscreen else None     # 창을 만들기 전에 읽는다 (Tk 창이 OpenCV 창과 겹치지 않게)
    flags = cv2.WINDOW_NORMAL | getattr(cv2, "WINDOW_FREERATIO", 0x100) | getattr(cv2, "WINDOW_GUI_NORMAL", 0x10)
    cv2.namedWindow(WINDOW, flags)
    cv2.setMouseCallback(WINDOW, on_mouse)
    if args.fullscreen:
        cv2.setWindowProperty(WINDOW, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
        print(f"screen : {fixed_size[0]}x{fixed_size[1]} (fullscreen)")
    else:
        cv2.resizeWindow(WINDOW, *SIZE)
    try:
        while True:
            if fixed_size:
                size = fixed_size                                   # 전체화면: 모니터 해상도로 그린다
            else:
                try:
                    _, _, ww, wh = cv2.getWindowImageRect(WINDOW)   # 창 모드: 창의 실제 크기 (그림과 터치 좌표를 1:1로 맞춘다)
                except cv2.error:
                    ww = wh = 0
                size = (ww, wh) if ww > 0 and wh > 0 else SIZE
            frame = booth.tick()
            shown["size"], shown["state"] = size, frame.state
            img = render(frame, size)                                # PIL(RGB) 한 장
            cv2.imshow(WINDOW, cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR))   # OpenCV는 BGR 순서
            key = cv2.waitKey(20) & 0xFF
            if key == 32:
                button.press()
            elif key in (ord("1"), ord("2"), ord("3"), ord("4")):
                booth.handle(("filter", FILTER_ORDER[key - ord("1")]))
            elif key == ord("b"):
                booth.handle(("back",))
            elif key in (27, ord("q")):
                break
    finally:
        camera.close()
        if hasattr(printer, "close"):
            printer.close()                                      # 공유 서버를 끄고 남은 사진을 지운다
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
