# EdgeSafe — Capstone Vision Node

ESP32-S3 카메라 영상으로부터 사람의 자세 좌표를 실시간 추출하여, 별도의 라즈베리파이에서 동작하는 낙상 분류 AI 모델로 전달하는 비전 파이프라인입니다.

## 시스템 아키텍처

```
┌──────────────────┐   MJPEG/HTTP      ┌──────────────────────┐   ZeroMQ/JSON   ┌────────────────────┐         ┌───────────┐
│  XIAO ESP32-S3   │ ───────────────▶  │  Raspberry Pi #1     │ ──────────────▶ │  Raspberry Pi #2   │ ──────▶ │  Mobile   │
│  Sense (OV2640)  │   port 81         │  Vision Node         │   port 5555     │  Fall Detection AI │         │   App     │
│                  │                   │  (MediaPipe Pose)    │                 │  (담당: 조원)        │         │           │
└──────────────────┘                   └──────────────────────┘                 └────────────────────┘         └───────────┘
```

상세 다이어그램과 데이터 형식은 [`docs/`](docs/) 폴더 참조.

## 본 레포 담당 범위

이 레포지토리는 **위 그림의 첫 두 단계** (ESP32 펌웨어 + Pi #1 비전 노드) 만 다룹니다.
세 번째 단계(낙상 분류 AI)는 별도 레포에서 담당하며, 이 레포에는 그쪽이 사용할 **인터페이스 명세서와 샘플 구독자 코드**만 포함되어 있습니다.

## 디렉토리 구조

```
capstone-vision/
├── README.md                       이 파일
├── LICENSE
├── .gitignore
│
├── docs/
│   ├── INTERFACE.md                ★ Pi#1 → Pi#2 데이터 명세서 (조원 전달용)
│   └── architecture.md             시스템 다이어그램, 통신 흐름
│
├── firmware/
│   └── EdgeSafe_ESP32S3_Stream/
│       └── EdgeSafe_ESP32S3_Stream.ino    XIAO ESP32-S3 MJPEG 스트리밍 펌웨어
│
├── vision_node/                    ★ Pi #1 (비전) 메인 코드
│   ├── vision_node.py              MediaPipe Pose 추출 + ZMQ 발행
│   ├── requirements.txt
│   └── README.md                   비전 노드 단독 실행 가이드
│
├── ai_node_example/                Pi #2 측 샘플 (조원 참고용)
│   ├── subscriber_example.py       ZMQ 구독자 데모
│   ├── requirements.txt
│   └── README.md
│
└── tools/
    └── diag_stream.py              ESP32 스트림 진단 (트러블슈팅용)
```

## 빠른 시작

### 1. ESP32 펌웨어 업로드
[`firmware/EdgeSafe_ESP32S3_Stream/`](firmware/EdgeSafe_ESP32S3_Stream/) 의 `.ino` 파일을 Arduino IDE 로 업로드.
보드 설정과 PSRAM/Partition 옵션은 `.ino` 파일 상단 주석 참조.

### 2. Pi #1 (비전 노드) 실행
[`vision_node/README.md`](vision_node/README.md) 참조.

### 3. Pi #2 (AI 노드) 환경 (조원 담당)
조원에게 다음 두 파일 전달:
- [`docs/INTERFACE.md`](docs/INTERFACE.md) — 데이터 형식 명세
- [`ai_node_example/`](ai_node_example/) — 동작 확인용 샘플

## 환경 요구사항

| 구성요소 | 사양 |
|---|---|
| 카메라 | XIAO ESP32-S3 Sense (OV2640) |
| 비전 보드 | Raspberry Pi 5 (aarch64) |
| OS | Raspberry Pi OS (Trixie 기반) |
| Python | 3.12 (3.13은 mediapipe 미지원, pyenv로 별도 설치) |
| Arduino ESP32 코어 | 2.0.18 또는 3.3.8 (양쪽 호환) |

## 영상 사양

- 해상도: 640 × 480 (VGA)
- 프레임률: ~10 fps (pose 처리 기준)
- 인코딩: MJPEG over HTTP

## 출력 데이터 (Pi #1 → Pi #2)

- 프로토콜: ZeroMQ PUB/SUB
- 주소: `tcp://<Pi#1 IP>:5555`
- 형식: JSON (UTF-8), 토픽 `pose`
- 페이로드: MediaPipe BlazePose 표준 33개 landmark + frame_id + timestamp

자세한 스키마는 [`docs/INTERFACE.md`](docs/INTERFACE.md).

## 트러블슈팅

ESP32 스트림이 첫 프레임에서 멈추거나 데이터가 안 들어올 때:

```bash
python tools/diag_stream.py
```

SOI/EOI 카운트, HTTP 헤더, 첫 프레임 이후 바이트를 출력해서 어디서 막혔는지 진단해줍니다.

## 라이센스

MIT License. 자세한 내용은 [LICENSE](LICENSE) 참조.

## 담당

- **비전 파트** (이 레포): ESP32 펌웨어, Pi #1 자세 추출
- **AI 파트** (별도 레포): Pi #2 낙상 분류 모델
- **앱 파트** (별도 레포): https://github.com/dndtjq1973-design/falls_app
