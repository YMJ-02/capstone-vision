# Vision Node (Raspberry Pi #1)

ESP32 카메라로부터 영상을 수신하여 MediaPipe Pose 로 33개 자세 좌표를 추출하고, ZeroMQ 로 발행하는 노드.

## 환경 요구사항

- Raspberry Pi 5 (aarch64)
- Raspberry Pi OS (Trixie 기반)
- Python **3.12** (3.13 은 mediapipe 미지원)
- 같은 WiFi 에 ESP32-S3 Sense 가 떠 있는 상태

## 설치

### Python 3.12 환경 준비 (Pi OS Trixie 는 기본이 3.13)

```bash
# 1) 빌드 의존성
sudo apt update
sudo apt install -y make build-essential libssl-dev zlib1g-dev libbz2-dev \
    libreadline-dev libsqlite3-dev wget curl llvm libncursesw5-dev xz-utils \
    tk-dev libxml2-dev libxmlsec1-dev libffi-dev liblzma-dev git

# 2) pyenv
curl -fsSL https://pyenv.run | bash

cat >> ~/.bashrc << 'EOF'

# pyenv
export PYENV_ROOT="$HOME/.pyenv"
[[ -d $PYENV_ROOT/bin ]] && export PATH="$PYENV_ROOT/bin:$PATH"
eval "$(pyenv init - bash)"
EOF
exec $SHELL

# 3) Python 3.12 설치 (5~10분 소요)
pyenv install 3.12.7

# 4) venv 생성
~/.pyenv/versions/3.12.7/bin/python -m venv ~/edgesafe-venv
source ~/edgesafe-venv/bin/activate
```

### 한글 로케일 (선택)

```bash
sudo apt install -y fonts-nanum fonts-noto-cjk
sudo dpkg-reconfigure locales
# ko_KR.UTF-8 UTF-8 에 스페이스로 체크 후 기본값 ko_KR.UTF-8 선택
sudo reboot
```

### 패키지 설치

```bash
source ~/edgesafe-venv/bin/activate
pip install -r requirements.txt
```

## 설정

`vision_node.py` 상단의 상수 수정:

```python
ESP32_IP        = "192.168.0.47"   # ESP32 의 IP 로 변경
ZMQ_BIND_ADDR   = "tcp://0.0.0.0:5555"
VISION_NODE_ID  = "vision-pi-01"
FPS_LIMIT       = 10
```

ESP32 IP 는 펌웨어 업로드 후 시리얼 모니터(115200 baud) 에서 확인 가능.
가능하면 라우터에서 MAC 기반 고정 IP 로 잡아두면 편리함.

## 실행

```bash
source ~/edgesafe-venv/bin/activate
export QT_QPA_PLATFORM=xcb       # Wayland 환경에서 필요
python vision_node.py
```

매번 입력하기 귀찮으면 venv activate 스크립트 끝에 추가:

```bash
echo 'export QT_QPA_PLATFORM=xcb' >> ~/edgesafe-venv/bin/activate
```

## 정상 동작 확인

콘솔 출력:
```
[ZMQ] Publishing on tcp://0.0.0.0:5555  topic='pose'
[Net] Connecting to http://192.168.0.47:81/stream
[Net] Stream connected, boundary=--edgesafeboundary
[Main] First frame received. Pose processing started.
[12:01:47] frame=1   published 33 landmarks
[12:01:47] frame=2   published 33 landmarks
...
```

화면 창 (`EdgeSafe Vision Node`):
- 영상이 실시간 흐름
- 사람이 들어오면 33개 점/연결선 표시
- `q` 키로 종료

## 트러블슈팅

| 증상 | 원인 / 해결 |
|---|---|
| `ModuleNotFoundError: cv2/mediapipe` | venv 진입 안 함. `source ~/edgesafe-venv/bin/activate` |
| `Could not find Qt platform plugin "wayland"` | `export QT_QPA_PLATFORM=xcb` 누락 |
| `[Net] Stream error: ConnectionError` | ESP32 IP 잘못됨, 또는 ESP32 가 다운됨 |
| 영상 첫 프레임에서 멈춤 | `tools/diag_stream.py` 로 진단 |
| `landmarks!` 메시지가 안 흐름 | 카메라에 사람이 안 보이거나 너무 멀리 있음 |
| 한글이 깨짐 | 로케일 설정 필요. 위 한글 로케일 섹션 참조 |

## 출력 데이터 명세

발행되는 메시지 형식은 [`../docs/INTERFACE.md`](../docs/INTERFACE.md) 참조.
