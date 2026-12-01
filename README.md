# 라즈베리파이 포토부스

손가락 개수로 필터를 고르고, 화면을 터치해 촬영한 뒤 QR 코드로 휴대폰에 사진을 받는 포토부스입니다.
IoT 과목 팀 프로젝트입니다. Mac과 라즈베리파이 5에서 카메라, 화면, 손 인식, 터치가 동작하는 것을 확인했습니다. 처음에는 감열 프린터로 인쇄할 계획이었지만 프린터를 쓸 수 없게 되어 QR 전달 방식으로 바꿨습니다.

하단의 설명은 제3자의 이해를 돕기 위해 생성형 AI를 이용하였으며, 부적절한 표현이 들어가 있을 수 있습니다.


![화면 구성: 초기, 모드 선택, 촬영 대기, 완료(QR)](docs/ui_overview.png)

## 한눈에 보기

| 구분 | 내용 |
|---|---|
| 입력 | CSI 카메라(ov5647, `rpicam-vid`로 읽음), 터치 모니터, 버튼(KY-004, GPIO) |
| 처리 | 라즈베리파이 5 (Debian 12, 64비트) · Python 3.11, OpenCV, MediaPipe |
| 출력 | 터치 모니터, 휴대폰(QR로 사진 받기, 라즈베리파이 자체 와이파이) |
| 특징 | 손가락 개수로 필터 선택 · 인터넷 없이 QR로 사진 전달 · 장치가 없어도 가상 장치로 개발 가능 |

## 진행 상황 (2026-11-29 기준)

| 항목 | 상태 | 비고 |
|---|---|---|
| 초기 → 모드 선택 → 연속 촬영(1/4컷) → 배출 흐름 | 완료 | |
| 손가락 개수로 필터 선택 | 완료 | MediaPipe 손 인식 모델 필요 |
| 필터 4종 (기본, 고대비, 고양이, 스케치) | 완료 | |
| 화면(UI) 모노크롬 테크 테마, 배출 연출 | 완료 | 라즈베리파이 실측 필요 |
| Figma 디자인 적용(초기·선택·인쇄 화면), 필름 프레임 | 완료 | 라즈베리파이 실측 필요 |
| QR로 사진 전달 | 완료 | Mac + 휴대폰 핫스팟에서 확인. 라즈베리파이 핫스팟 설정 예정 |
| 전체화면 해상도 대응 | 진행 중 | 모니터 해상도 확인 후 실측 |
| 라즈베리파이 5에 코드 적용 | 완료 | 이전 UI 기준. 새 UI는 속도·터치 실측 필요 |
| CSI 카메라 연결 | 완료 | `rpicam-vid` 사용, 거꾸로 설치되어 180도 회전 설정 |
| 감열 프린터 연결 | 취소 | 프린터를 쓸 수 없게 되어 QR 전달로 대체 |
| 부팅 시 자동 실행 | 예정 | |
| 외관(박스) 제작 | 예정 | |
| 필터 품질 개선 | 예정 | 스티커 기울기 대응 |

## 화면 (UI)

모노크롬 테크 테마(검정·차콜·실버, 가는 선, 기계 로그 글자)입니다. 초기·모드 선택·배출 화면은 Figma로 디자인한 이미지를 쓰고, 촬영 화면은 코드로 그립니다. 흐름은 초기 화면 → 1컷/4컷 선택 → 촬영 → 배출입니다.

| 초기 | 모드 선택 | 촬영 대기 | 완료 (QR) |
|---|---|---|---|
| ![초기](docs/ui_home.png) | ![선택](docs/ui_select.png) | ![촬영](docs/ui_live.png) | ![배출](docs/ui_done.png) |

| 상태 | 내용 |
|---|---|
| 초기 | 제목과 `touch to start` 버튼. 화면을 누르면 시작 |
| 모드 선택 | 카드를 눌러 1컷 / 4컷을 고르고(테두리 강조), `select` 버튼으로 넘어감 |
| 촬영 대기 | 카메라 미리보기, 필터 4개(터치 또는 손 모양), SHUTTER |
| 카운트다운 | 3, 2, 1 숫자가 커졌다 작아지며 사라짐. 한 번 눌러서 컷 수만큼 자동으로 반복 |
| 촬영 | 흰색 플래시, `SHUTTER CLICK`, 찍힌 컷의 작은 미리보기 |
| 배출 | 배출구에서 필름 스트립이 스프링처럼 튕기며 나오고, 하얗고 흐린 상태에서 선명해지며, 끝나면 `READY` 표시등이 켜짐 |
| 완료 | 오른쪽에 1. 와이파이 QR, 2. 사진 QR을 위에서 아래로 표시. 누르거나 45초 지나면 초기 화면 |

- 화면 틀은 800x480 기준에서 그린 뒤 모니터 크기에 맞게 확대하고, 카메라 사진만 따로 붙인다
- Figma 화면 이미지는 `assets/ui/`에 있다. 위치는 Figma 프레임 좌표를 그대로 옮겼고, 파일이 없으면 코드로 그린 모양으로 대체된다
- 터치 영역과 그림은 같은 배치표를 쓴다 (`render.py`의 `hit_test`)
- 사진 스트립은 `strip.py`가 한 장의 세로 이미지로 합친다 (4컷이면 한 장)

**사진 스트립**: 필름 프레임(`assets/frames/`)의 창 자리에 사진을 넣고, 아래에 날짜와 컷 수를 붙인다. 폭은 384점이다.

<img src="docs/photo_strip.png" alt="4컷 사진 스트립 예시" width="160">

## QR로 사진 받기

라즈베리파이가 자체 와이파이(핫스팟)를 켜고, `share.py`가 작은 웹 서버를 띄운다. 인터넷이 없어도 동작하고, 사진은 이 기기 밖으로 나가지 않는다.

촬영이 끝나면 화면 오른쪽에 순서대로 안내한다.

1. **와이파이 QR**(`1. CONNECT WIFI`)을 휴대폰 카메라로 찍어 포토부스 와이파이에 연결한다. 스트립이 나오는 동안에도 보여서 미리 연결할 수 있다
2. **사진 QR**(`2. SCAN TO SAVE`)을 찍는다. 저장이 끝나면 나타난다
3. 휴대폰 브라우저에서 사진 페이지가 열리면 `사진 저장` 버튼이나 길게 눌러서 저장한다

| 결정 | 이유 |
|---|---|
| 클라우드 대신 라즈베리파이 자체 와이파이 | 발표장 인터넷 상태와 관계없이 동작하고, 얼굴 사진이 외부 서버에 올라가지 않는다 |
| 사진 주소에 무작위 코드(8글자)를 붙임 | 번호만 바꿔 다른 사람의 사진을 열 수 없게 하려고 |
| 10분 뒤 자동 삭제, 프로그램 종료 시에도 삭제 | 찍은 사진이 기기에 남지 않게 하려고 |
| `printer.py`와 같은 사용법으로 만듦 | 장치 파일만 바꿔 끼우면 되어 `booth.py`를 거의 고치지 않았다 |

교내·공용 와이파이는 기기끼리의 접속을 막는 경우가 많아, 같은 와이파이에 있어도 사진 페이지가 열리지 않을 수 있다. Mac에서 시험할 때는 휴대폰 개인 핫스팟에 Mac을 연결하면 된다.

## 동작 방식

1. **초기 → 모드 선택 → 촬영 대기**: 카메라 미리보기를 보여 주며 손 모양 또는 터치로 필터를 고른다
2. **SHUTTER(또는 SPACE)**: 카운트다운 → 촬영을 컷 수만큼 자동으로 반복한다
3. **컷마다 필터 적용**: 사진 한 장씩 처리해 모아 둔다
4. **스트립 합성 → 저장 → 배출 연출**: 저장은 별도 스레드로 실행해 화면이 멈추지 않는다
5. 완료 화면에 사진 QR을 띄운다. 저장에 실패하면 안내를 띄우고 초기 화면으로 돌아온다. 찍은 사진은 메모리에서 지운다

키보드: SPACE 시작/다음, 1~4 필터, b 뒤로, ESC/q 종료

## 필터

손가락 개수(엄지 제외)로 필터를 고른다.

| 손 모양 | 필터 | 설명 |
|---|---|---|
| 주먹 / 손바닥 / 손 없음 | basic | 기본 |
| 검지 1개 | contrast | 명암을 강하게 |
| V 사인 (2개) | cat | 얼굴에 고양이 귀·코·수염 |
| 3개 | sketch | 연필 스케치 |

![필터 비교](docs/filter_compare.png)

위 줄은 화면에 보이는 모습, 아래 줄은 감열 프린터로 실제 찍힐 흑백 점 이미지다.

**설계 결정과 이유**

| 결정 | 이유 |
|---|---|
| 손가락 개수는 직접 만든 규칙으로 판별 | MediaPipe는 관절 좌표만 준다. 손목에서 손가락 끝까지의 거리가 두 번째 마디까지의 거리보다 1.2배 넘게 멀면 "펴짐"으로 판단한다. 거리로 비교하므로 손이 기울어도 맞는다 |
| 엄지는 세지 않음 | 엄지는 굽는 방향이 달라 오판이 잦다. 네 손가락만 세어 0~4로 구분한다 |
| 같은 결과가 연속 4번일 때만 필터 변경 | 한 프레임짜리 오인식을 무시한다 |
| 인식은 N프레임마다, 축소 해상도(320x240)로 | 라즈베리파이의 CPU 부담을 줄이기 위해서 |
| 필터는 촬영한 한 장에만 적용 | 미리보기에서 매 프레임 처리하지 않아도 되어 가볍다 |
| 피부 보정 같은 미세한 필터는 제외 | 감열 프린터는 흑백 점으로 찍어서 미세한 톤 변화가 인쇄물에서 거의 보이지 않는다 |
| 결과 화면에 인쇄용 이미지를 그대로 표시 | 사용자가 실제로 찍힐 모습을 미리 볼 수 있다 |

## 구조

장치와 닿는 파일(`camera.py`, `button.py`, `share.py`, `printer.py`)을 따로 분리했다. 실물이 없으면 자동으로 가상 장치로 대체되고, 장치가 바뀌면 이 파일들과 `config.py`만 고치면 된다. 프린터를 QR 전달로 바꿀 때도 `share.py`를 추가하는 것으로 끝났다.

![하드웨어 구성도](docs/diagram_hardware.png)

![소프트웨어 구성도](docs/diagram_software.png)

| 파일 | 역할 |
|---|---|
| `main_cv.py` | 실행 파일 (OpenCV 창). Mac에서 권장 |
| `main.py` | 실행 파일 (Tkinter). 최신 Tk 환경용 |
| `booth.py` | 동작 순서(상태 머신) |
| `render.py` | 화면 이미지 그리기 (테마, 장식, 레이아웃) |
| `strip.py` | 찍은 사진을 필름 프레임에 넣어 세로 스트립으로 합침 |
| `share.py` | QR 전달용 웹 서버 (사진 저장, 페이지 제공, 자동 삭제) |
| `assets/ui/`, `assets/frames/` | 화면 이미지, 필름 프레임 |
| `camera.py` `button.py` `printer.py` | 장치 접근 (없으면 가상 장치). `printer.py`는 감열 프린터용으로 남겨 둠 |
| `hand_gesture.py` | MediaPipe 손 인식 + 손가락 개수 판별 |
| `filters.py` `face_sticker.py` | 필터와 고양이 스티커 |
| `image_utils.py` | 프린터 폭 맞춤, 1비트 변환 |
| `config.py` | 모든 설정값 |
| `make_stickers.py` | 스티커 PNG 생성 |
| `tests/test_pipeline.py` | 하드웨어 없이 돌리는 검증 |

## 시작하기 (Mac)

Python 3.9 이상. 아래는 실제로 동작을 확인한 순서다.

```bash
git clone https://github.com/angelnumb8r/raspberry-pi-photobooth.git
cd raspberry-pi-photobooth

python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install "opencv-python>=4.8,<5" pillow numpy python-escpos pyusb gpiozero
python -m pip install --no-compile mediapipe
```

손 인식 모델은 저장소에 없으므로 따로 내려받는다 (약 7.8MB).

```bash
curl -L -o models/hand_landmarker.task \
  https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task
```

검증과 실행:

```bash
python tests/test_pipeline.py     # 마지막 줄이 ALL PASSED면 정상
python main_cv.py                 # 화면을 터치(클릭)하거나 SPACE로 진행, ESC 또는 q로 종료
```

시작할 때 터미널에 어떤 장치가 실물이고 어떤 것이 가상인지 출력된다. 카메라가 없으면 `config.py`의 `FAKE_CAMERA_IMAGE = "tests/sample.jpg"`로 사진을 대신 쓸 수 있다.

## 라즈베리파이에서

라즈베리파이 5 (Raspberry Pi OS 64비트, Debian 12, Python 3.11)에서 실행한다.

| 단계 | 통과 기준 | 상태 |
|---|---|---|
| 1. OS 설치 (64비트 + 데스크톱) | 부팅됨 | 완료 |
| 2. 접속(VNC), 환경 확인 | `aarch64` 확인 | 완료 |
| 3. 코드 받기, 패키지·모델 설치 | 위 설치 확인 명령 통과 | 완료 |
| 4. 화면 실행 | 얼굴과 필터가 보임, 터치 동작 | 완료 (이전 UI 기준) |
| 5. 버튼 배선 | 누르면 촬영 시작 | 예정 |
| 6. 핫스팟 켜기, QR 전달 | 휴대폰으로 사진 저장 | 예정 |
| 7. 통합, 자동 시작 | 전원만 켜면 포토부스 실행 | 예정 |

```bash
python main_cv.py --fullscreen    # 라즈베리파이에서는 전체화면으로 실행
```

- 카메라는 CSI(플랫 케이블) 방식이라 `lsusb`에 보이지 않는다. `camera.py`가 USB 카메라가 없고 `rpicam-vid`가 있으면 자동으로 CSI 방식을 쓴다
- 카메라 방향처럼 기기마다 다른 설정은 `config_local.py`에 적는다 (저장소에 올리지 않음). 예: `RPICAM_EXTRA_ARGS = ["--rotation", "180"]`
- 저장 공간이 부족하면 패키지를 `pip install --no-cache-dir --no-compile`로 설치한다
- MediaPipe 설치에는 64비트 OS가 필요하다 ([공식 설정 안내](https://developers.google.com/edge/mediapipe/solutions/setup_python) 기준 Raspberry Pi OS 64-bit)
- 버튼 모듈(KY-004)은 GPIO 보호를 위해 5V가 아닌 3.3V에 연결한다
- 핫스팟은 `nmcli device wifi hotspot` 명령으로 켠다. 핫스팟을 켜면 라즈베리파이의 주소는 보통 `10.42.0.1`이다
- 핫스팟을 켜면 라즈베리파이가 다른 와이파이에 동시에 연결되지 않으므로, VNC 접속도 이 핫스팟으로 한다

## 설정 (`config.py`)

| 항목 | 설명 |
|---|---|
| `CAMERA_INDEX` | USB 카메라 번호 (`ls /dev/video*`로 확인) |
| `RPICAM_EXTRA_ARGS` | CSI 카메라(`rpicam-vid`)에 넘길 추가 옵션. 예: `["--rotation", "180"]` (`config_local.py`에 적음) |
| `OUTPUT_MODE` | `"share"`(QR 전달, 기본) / `"print"`(감열 프린터) |
| `SHARE_PORT`, `SHARE_HOST` | 사진 페이지 웹 서버의 포트와 주소. 주소는 `None`이면 자동 |
| `SHARE_KEEP_SECONDS` | 사진 보관 시간(초). 기본 600초(10분) |
| `WIFI_SSID`, `WIFI_PASSWORD` | 와이파이 QR에 넣을 핫스팟 이름과 비밀번호. `config_local.py`에 적는다 (저장소에 올리지 않음) |
| `SCREEN_SIZE` | 전체화면 해상도. `None`이면 자동 |
| `PRINT_WIDTH` | 사진 스트립의 가로 크기(점). 감열 프린터 58mm 기준 384 |
| `PRINTER_USB_IDS` | `"print"` 모드에서 프린터 `(vendor_id, product_id)` (`lsusb`로 확인) |
| `GPIO_BUTTON_PIN`, `BUTTON_PULL_UP` | 버튼 핀 번호와 극성 (반응이 반대면 `BUTTON_PULL_UP`을 바꿈) |
| `CAMERA_SIZE`, `DETECT_SIZE`, `DETECT_EVERY_N_FRAMES` | 미리보기가 끊길 때 조정 |

## 문제 해결 기록

개발 중 만난 문제와 해결 방법.

| 문제 | 원인 | 해결 |
|---|---|---|
| `mp.solutions`가 없다는 오류 | 최신 MediaPipe에서 예전 API가 제거됨 | Tasks API(`HandLandmarker`)로 변경하고 모델 파일을 따로 내려받음 |
| 얼굴을 못 찾음 | OpenCV 5.x에는 얼굴 검출용 Haar 파일이 빠져 있음 | `opencv-python<5`로 고정 |
| `mediapipe` 설치가 마지막에 실패 | 패키지 안의 테스트 파일 때문에 pip의 컴파일 단계에서 오류 | `--no-compile` 옵션으로 설치 |
| Tk 창이 비어 보임 | macOS 기본 Python의 Tk 8.5 문제 | OpenCV 창(`main_cv.py`)으로 대체 |
| 카메라가 열리지 않음 | macOS가 터미널의 카메라 접근을 허용하지 않음 | 시스템 설정에서 터미널의 카메라 권한을 켜고 터미널을 다시 시작 |
| 라즈베리파이에서 `No space left on device` | microSD 저장 공간 부족 | pip 캐시를 지운 뒤 `--no-cache-dir`로 설치 |
| 카메라가 `lsusb`에 보이지 않음 | USB가 아니라 CSI 카메라 | `rpicam-vid` 방식으로 읽음 (`camera.py`) |
| 라즈베리파이 영상이 뒤집힘 | 카메라가 거꾸로 설치됨 | `config_local.py`에 180도 회전 설정 (상하 반전이 아닌 회전) |
| 폴더를 옮긴 뒤 `python: command not found` | 가상환경은 만든 경로를 기억함 | 폴더를 옮긴 뒤에는 `.venv`를 새로 만들어 다시 설치 |

## 한계와 개선 계획

- 새 UI의 라즈베리파이 속도와 터치, 전체화면 해상도, 라즈베리파이 핫스팟에서의 QR 전달, 부팅 시 자동 실행, 장시간 구동은 아직 실물로 검증하지 못했다
- 고양이 스티커는 정면 얼굴 기준이라 고개를 기울이면 스티커가 따라 기울지 않는다. MediaPipe Face Landmarker로 눈 좌표를 쓰면 개선할 수 있다
- 화면 글자는 영어로만 표시한다

## 문서

- [개발 일지 양식](docs/dev_log_template.md)
- 구성도와 흐름도 이미지: `docs/`

## 라이선스와 출처

- 코드: 별도 라이선스 파일은 아직 없다
- 글꼴 Press Start 2P: SIL Open Font License 1.1 (`assets/fonts/OFL.txt`)
- 글꼴 Bitcount Grid Single: SIL Open Font License 1.1 (`assets/fonts/OFL_Bitcount.txt`)
- 화면 이미지(`assets/ui/`): 팀에서 Figma로 제작. 초기 화면의 카메라 사진은 생성형 AI로 만든 이미지
- 필름 프레임(`assets/frames/`): 생성형 AI로 만든 이미지를 흑백으로 정리
- `tests/sample.jpg`: scikit-image 샘플 이미지(우주비행사). 테스트와 문서 이미지용
- 고양이 스티커와 화면 장식: 이 저장소의 코드(`make_stickers.py`, `render.py`)로 직접 그림
- 손 인식 모델(`hand_landmarker.task`)은 저장소에 포함하지 않으며 Google MediaPipe에서 내려받는다
