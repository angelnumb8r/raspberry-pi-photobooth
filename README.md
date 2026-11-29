# 라즈베리파이 포토부스

손가락 개수로 필터를 고르고, 버튼을 누르면 촬영해서 감열 프린터로 인쇄하는 포토부스입니다.
IoT 과목 팀 프로젝트입니다. Mac과 라즈베리파이 5에서 카메라, 화면, 손 인식, 터치가 동작하는 것을 확인했습니다. 감열 프린터는 도착 전이라 지금은 가상 프린터(PNG 저장)를 씁니다.

하단의 설명은 제3자의 이해를 돕기 위해 생성형 AI를 이용하였으며, 부적절한 표현이 들어가 있을 수 있습니다.


![화면 구성: 초기, 모드 선택, 촬영 대기, 인쇄](docs/ui_overview.png)

## 한눈에 보기

| 구분 | 내용 |
|---|---|
| 입력 | CSI 카메라(ov5647, `rpicam-vid`로 읽음), 터치 모니터, 버튼(KY-004, GPIO) |
| 처리 | 라즈베리파이 5 (Debian 12, 64비트) · Python 3.11, OpenCV, MediaPipe |
| 출력 | 터치 모니터, 58mm 감열 POS 프린터(USB, ESC/POS, 도착 전) |
| 특징 | 손가락 개수로 필터 선택 · 인쇄용 흑백(1비트) 변환 · 장치가 없어도 가상 장치로 개발 가능 |

## 진행 상황 (2026-11-29 기준)

| 항목 | 상태 | 비고 |
|---|---|---|
| 초기 → 모드 선택 → 연속 촬영(1/4컷) → 배출 흐름 | 완료 | 가상 프린터 |
| 손가락 개수로 필터 선택 | 완료 | MediaPipe 손 인식 모델 필요 |
| 필터 4종 (기본, 고대비, 고양이, 스케치) | 완료 | |
| 화면(UI) 모노크롬 테크 테마, 배출 연출 | 완료 | 라즈베리파이 실측 필요 |
| Figma 디자인 적용(초기·선택·인쇄 화면), 필름 프레임 인쇄 | 완료 | 라즈베리파이 실측 필요 |
| 라즈베리파이 5에 코드 적용 | 완료 | 이전 UI 기준. 새 UI는 속도·터치 실측 필요 |
| CSI 카메라 연결 | 완료 | `rpicam-vid` 사용, 거꾸로 설치되어 180도 회전 설정 |
| 버튼 · 감열 프린터 실물 연결 | 예정 | 프린터 도착 전 |
| 부팅 시 자동 실행 | 예정 | |
| 외관(박스) 제작 | 예정 | |
| 필터 품질 개선 | 예정 | 인쇄 변환 조정, 스티커 기울기 대응 |

## 화면 (UI)

모노크롬 테크 테마(검정·차콜·실버, 가는 선, 기계 로그 글자)입니다. 초기·모드 선택·인쇄 화면은 Figma로 디자인한 이미지를 쓰고, 촬영 화면은 코드로 그립니다. 흐름은 초기 화면 → 1컷/4컷 선택 → 촬영 → 배출입니다.

| 초기 | 모드 선택 | 촬영 대기 | 배출 (완료) |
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
| 완료 | `TAKE YOUR PHOTO`, 누르거나 10초 지나면 초기 화면 |

- 화면 틀은 800x480 기준에서 그린 뒤 모니터 크기에 맞게 확대하고, 카메라 사진만 따로 붙인다
- Figma 화면 이미지는 `assets/ui/`에 있다. 위치는 Figma 프레임 좌표를 그대로 옮겼고, 파일이 없으면 코드로 그린 모양으로 대체된다
- 터치 영역과 그림은 같은 배치표를 쓴다 (`render.py`의 `hit_test`)
- 인쇄될 스트립은 `strip.py`가 한 장의 세로 이미지로 합친다 (4컷이면 한 번에 인쇄)

**인쇄물**: 필름 프레임(`assets/frames/`)의 창 자리에 사진을 넣고, 아래에 날짜와 컷 수를 붙인다. 감열 프린터용 1비트 이미지이며 폭은 384점이다.

<img src="docs/print_strip.png" alt="4컷 인쇄물 예시" width="160">

## 동작 방식

1. **초기 → 모드 선택 → 촬영 대기**: 카메라 미리보기를 보여 주며 손 모양 또는 터치로 필터를 고른다
2. **SHUTTER(또는 SPACE)**: 카운트다운 → 촬영을 컷 수만큼 자동으로 반복한다
3. **컷마다 필터 적용**: 사진 한 장씩 처리해 모아 둔다
4. **스트립 합성 → 인쇄 → 배출 연출**: 인쇄는 별도 스레드로 실행해 화면이 멈추지 않는다
5. 프린터 오류가 나면 안내를 띄우고 완료 화면을 거쳐 초기 화면으로 돌아온다. 찍은 사진은 메모리에서 지운다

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

장치와 닿는 파일(`camera.py`, `button.py`, `printer.py`)을 따로 분리했다. 실물이 없으면 자동으로 가상 장치로 대체되고, 부품이 도착하면 이 파일들과 `config.py`만 실물에 맞추면 된다.

![하드웨어 구성도](docs/diagram_hardware.png)

![소프트웨어 구성도](docs/diagram_software.png)

| 파일 | 역할 |
|---|---|
| `main_cv.py` | 실행 파일 (OpenCV 창). Mac에서 권장 |
| `main.py` | 실행 파일 (Tkinter). 최신 Tk 환경용 |
| `booth.py` | 동작 순서(상태 머신) |
| `render.py` | 화면 이미지 그리기 (테마, 장식, 레이아웃) |
| `strip.py` | 찍은 사진을 필름 프레임에 넣어 인쇄용 세로 스트립으로 합침 |
| `assets/ui/`, `assets/frames/` | Figma 화면 이미지, 인쇄용 필름 프레임 |
| `camera.py` `button.py` `printer.py` | 장치 접근 (없으면 가상 장치) |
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
| 6. 프린터 연결 | 종이로 인쇄됨 | 예정 (프린터 도착 전) |
| 7. 통합, 자동 시작 | 전원만 켜면 포토부스 실행 | 예정 |

```bash
python main_cv.py --fullscreen    # 라즈베리파이에서는 전체화면으로 실행
```

- 카메라는 CSI(플랫 케이블) 방식이라 `lsusb`에 보이지 않는다. `camera.py`가 USB 카메라가 없고 `rpicam-vid`가 있으면 자동으로 CSI 방식을 쓴다
- 카메라 방향처럼 기기마다 다른 설정은 `config_local.py`에 적는다 (저장소에 올리지 않음). 예: `RPICAM_EXTRA_ARGS = ["--rotation", "180"]`
- 저장 공간이 부족하면 패키지를 `pip install --no-cache-dir --no-compile`로 설치한다
- MediaPipe 설치에는 64비트 OS가 필요하다 ([공식 설정 안내](https://developers.google.com/edge/mediapipe/solutions/setup_python) 기준 Raspberry Pi OS 64-bit)
- 버튼 모듈(KY-004)은 GPIO 보호를 위해 5V가 아닌 3.3V에 연결한다
- 프린터는 자체 전원 어댑터를 쓰고 라즈베리파이 전원과 분리한다

## 설정 (`config.py`)

| 항목 | 설명 |
|---|---|
| `CAMERA_INDEX` | USB 카메라 번호 (`ls /dev/video*`로 확인) |
| `RPICAM_EXTRA_ARGS` | CSI 카메라(`rpicam-vid`)에 넘길 추가 옵션. 예: `["--rotation", "180"]` (`config_local.py`에 적음) |
| `PRINTER_USB_IDS` | 프린터 `(vendor_id, product_id)` (`lsusb`로 확인). `None`이면 가상 프린터 |
| `PRINT_WIDTH` | 프린터 가로 점 수 (58mm는 보통 384) |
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

- 새 UI의 라즈베리파이 속도와 터치, 버튼, 감열 프린터, 부팅 시 자동 실행, 장시간 구동은 아직 실물로 검증하지 못했다
- 고양이 스티커는 정면 얼굴 기준이라 고개를 기울이면 스티커가 따라 기울지 않는다. MediaPipe Face Landmarker로 눈 좌표를 쓰면 개선할 수 있다
- 인쇄 변환(대비, 밝기, 디더링 방식) 조정으로 인쇄 품질을 높일 수 있다
- 화면 글자는 영어로만 표시한다

## 문서

- [개발 일지 양식](docs/dev_log_template.md)
- 구성도와 흐름도 이미지: `docs/`

## 라이선스와 출처

- 코드: 별도 라이선스 파일은 아직 없다
- 글꼴 Press Start 2P: SIL Open Font License 1.1 (`assets/fonts/OFL.txt`)
- 글꼴 Bitcount Grid Single: SIL Open Font License 1.1 (`assets/fonts/OFL_Bitcount.txt`)
- 화면 이미지(`assets/ui/`): 팀에서 Figma로 제작. 초기 화면의 카메라 사진은 저장소에 포함하지 않으며, 없으면 코드로 그린 아이콘이 나온다
- 필름 프레임(`assets/frames/`): 생성형 AI로 만든 이미지를 인쇄용 흑백으로 정리
- `tests/sample.jpg`: scikit-image 샘플 이미지(우주비행사). 테스트와 문서 이미지용
- 고양이 스티커와 화면 장식: 이 저장소의 코드(`make_stickers.py`, `render.py`)로 직접 그림
- 손 인식 모델(`hand_landmarker.task`)은 저장소에 포함하지 않으며 Google MediaPipe에서 내려받는다
