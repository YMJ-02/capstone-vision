# Vision Node (Raspberry Pi #1)

ESP32 카메라로부터 영상을 수신하여 MediaPipe Pose 로 33개 자세 좌표를 추출하고, ZeroMQ 로 발행하는 노드.

## 환경 요구사항

- Raspberry Pi 5 (aarch64)
- Raspberry Pi OS (Trixie 기반)
- Python **3.12** (3.13 은 mediapipe 미지원)
- 같은 WiFi 에 ESP32-S3 Sense 가 떠 있는 상태

---

## 🚀 매번 실행하는 방법 (이미 셋업 완료된 경우)

이 섹션이 일상적으로 사용하는 절차입니다. 최초 셋업은 아래 "최초 환경 셋업" 섹션 참조.

### 1. 가상환경 진입

```bash
source ~/edgesafe-venv/bin/activate
```

성공하면 프롬프트 앞에 `(edgesafe-venv)` 가 붙음:
```
zxdh@Zxdh:~ $
↓
(edgesafe-venv) zxdh@Zxdh:~ $
```

### 2. Qt 디스플레이 백엔드 설정 (Wayland 환경에서 필수)

```bash
export QT_QPA_PLATFORM=xcb
```

### 3. 비전 노드 실행

```bash
cd ~/capstone-vision/vision_node     # 코드 위치로 이동
python vision_node.py
```

실행 중 종료는 영상 창에서 `q` 키, 또는 터미널에서 `Ctrl+C`.

### 한 줄로 실행하기 (선택)

매번 세 줄 입력하기 귀찮으면 venv 진입 시 자동으로 환경변수 설정되도록:

```bash
echo 'export QT_QPA_PLATFORM=xcb' >> ~/edgesafe-venv/bin/activate
```

또는 시연용 원샷 스크립트 만들기:

```bash
cat > ~/run_vision.sh << 'EOF'
#!/bin/bash
source ~/edgesafe-venv/bin/activate
export QT_QPA_PLATFORM=xcb
cd ~/capstone-vision/vision_node
python vision_node.py
EOF
chmod +x ~/run_vision.sh
```

다음부터는:
```bash
~/run_vision.sh
```

### 정상 동작 확인

콘솔에 이렇게 흐르면 OK:
```
[ZMQ] Publishing on tcp://0.0.0.0:5555  topic='pose'
[Net] Connecting to http://192.168.0.47:81/stream
[Net] Stream connected, boundary=--edgesafeboundary
[Main] First frame received. Pose processing started.
[12:01:47] frame=1   published 33 landmarks
[12:01:47] frame=2   published 33 landmarks
...
```

영상 창 (`EdgeSafe Vision Node`):
- 영상이 실시간 흐름
- 사람이 들어오면 33개 점/연결선 표시
- `q` 키로 종료

---

## 🛠 최초 환경 셋업 (한 번만)

새 라즈베리파이 보드에서 처음 시작할 때만 실행. 이미 동작 중인 보드라면 건너뛰세요.

### 1. Python 3.12 환경 준비

Pi OS Trixie 는 Python 3.13 이 기본이라 mediapipe 가 설치 안 됩니다. pyenv 로 3.12 별도 설치 필요.

```bash
# 빌드 의존성
sudo apt update
sudo apt install -y make build-essential libssl-dev zlib1g-dev libbz2-dev \
    libreadline-dev libsqlite3-dev wget curl llvm libncursesw5-dev xz-utils \
    tk-dev libxml2-dev libxmlsec1-dev libffi-dev liblzma-dev git

# pyenv 설치
curl -fsSL https://pyenv.run | bash

# 셸 설정 추가
cat >> ~/.bashrc << 'EOF'

# pyenv
export PYENV_ROOT="$HOME/.pyenv"
[[ -d $PYENV_ROOT/bin ]] && export PATH="$PYENV_ROOT/bin:$PATH"
eval "$(pyenv init - bash)"
EOF
exec $SHELL

# Python 3.12 설치 (5~10분 소요)
pyenv install 3.12.7

# venv 생성
~/.pyenv/versions/3.12.7/bin/python -m venv ~/edgesafe-venv
```

### 2. 한글 로케일 (선택)

```bash
sudo apt install -y fonts-nanum fonts-noto-cjk
sudo dpkg-reconfigure locales
# ko_KR.UTF-8 UTF-8 에 스페이스로 체크 후 기본값 ko_KR.UTF-8 선택
sudo reboot
```

### 3. 레포 클론 + 패키지 설치

```bash
cd ~
git clone https://github.com/YMJ-02/capstone-vision.git
cd capstone-vision/vision_node

source ~/edgesafe-venv/bin/activate
pip install -r requirements.txt
```

### 4. 설정 수정

`vision_node.py` 상단 상수를 본인 환경에 맞게 수정:

```python
ESP32_IP        = "192.168.0.47"   # ESP32 시리얼 모니터에서 확인한 IP
ZMQ_BIND_ADDR   = "tcp://0.0.0.0:5555"
VISION_NODE_ID  = "vision-pi-01"
FPS_LIMIT       = 10
```

ESP32 IP 는 펌웨어 업로드 후 시리얼 모니터(115200 baud) 에서 확인 가능. 가능하면 라우터에서 MAC 기반 고정 IP 로 잡아두면 편리함.

### 5. 첫 실행

위 "🚀 매번 실행하는 방법" 섹션의 절차대로.

---

## 트러블슈팅

| 증상 | 원인 / 해결 |
|---|---|
| `ModuleNotFoundError: cv2/mediapipe` | venv 진입 안 함. `source ~/edgesafe-venv/bin/activate` |
| `Could not find Qt platform plugin "wayland"` | `export QT_QPA_PLATFORM=xcb` 누락 |
| `[Net] Stream error: ConnectionError` | ESP32 IP 잘못됨, 또는 ESP32 가 다운됨 |
| 영상 첫 프레임에서 멈춤 | `tools/diag_stream.py` 로 진단 |
| `landmarks!` 메시지가 안 흐름 | 카메라에 사람이 안 보이거나 너무 멀리 있음 |
| 한글이 깨짐 | 로케일 설정 필요. 위 한글 로케일 섹션 참조 |
| `bash: pyenv: command not found` | 셸 설정이 적용 안 됨. `exec $SHELL` 또는 새 터미널 열기 |

## 출력 데이터 명세

발행되는 메시지 형식은 [`../docs/INTERFACE.md`](../docs/INTERFACE.md) 참조.
