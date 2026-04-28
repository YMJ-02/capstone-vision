# 시스템 아키텍처

## 전체 데이터 흐름

```mermaid
flowchart LR
    A[XIAO ESP32-S3 Sense<br/>OV2640 카메라]
    B[Raspberry Pi #1<br/>Vision Node<br/>MediaPipe Pose]
    C[Raspberry Pi #2<br/>AI Node<br/>Fall Classifier]
    D[Mobile App<br/>falls_app]

    A -->|MJPEG/HTTP<br/>port 81<br/>VGA 640x480 ~10fps| B
    B -->|ZeroMQ PUB/SUB<br/>port 5555<br/>JSON ~10Hz, ~1KB| C
    C -->|HTTP/MQTT/WebSocket<br/>알림| D
```

## 각 단계 책임

### 1. ESP32 → Pi #1
- ESP32 가 HTTP 서버 (`:81`) 를 띄우고 `multipart/x-mixed-replace` 형식으로 MJPEG 스트림 송출
- Pi #1 이 `requests` 로 클라이언트 접속하여 프레임을 디코드
- Content-Length 기반으로 정확하게 JPEG 파싱 (FF D8 / FF D9 단순 매칭은 False positive 발생)

### 2. Pi #1 내부
- 별도 스레드에서 네트워크 수신 → 항상 최신 프레임만 유지 (오래된 프레임 자동 폐기)
- 메인 스레드에서 MediaPipe Pose 추론
- 추론 결과 33개 landmark 를 ZeroMQ PUB 으로 발행

### 3. Pi #1 → Pi #2
- ZeroMQ PUB/SUB (브로커 없는 P2P)
- 토픽: `pose`
- 페이로드: JSON (`node_id`, `frame_id`, `timestamp`, `image_size`, `landmarks[33]`)
- 데이터 형식 상세: [INTERFACE.md](INTERFACE.md)

### 4. Pi #2 → App
- 별도 레포에서 담당. 본 레포 범위 외.

## 동시성 설계 (Pi #1)

```
[Reader Thread]                 [Main Thread]
─────────────────               ───────────────
 ESP32 소켓 read                   latest_frame copy
        │                              │
        │ JPEG 파싱                     │ FPS 제한 체크
        ▼                              ▼
  latest_frame (lock)              MediaPipe Pose
        ▲                              │
        │ 항상 덮어쓰기                  ▼
        │ (오래된 건 폐기)              draw_landmarks
                                       │
                                       ▼
                                   cv2.imshow
                                       │
                                       ▼
                                  ZMQ publisher.send
```

이 구조의 효과:
- 네트워크 IO 가 Pose 추론 대기로 막히지 않음
- 메인 루프가 처리할 때마다 항상 최신 프레임 사용 → 카메라 움직임이 즉각 반영
- TCP 버퍼에 묵은 프레임이 쌓이지 않음

## 통신 프로토콜 선택 근거

| 후보 | 채택 여부 | 이유 |
|---|---|---|
| TCP raw socket | ❌ | 재연결, framing 직접 구현 부담 |
| HTTP polling | ❌ | 10Hz 폴링은 비효율적 |
| MQTT | ❌ | 브로커(Mosquitto 등) 별도 구동 필요 |
| WebSocket | ⛔ | 가능하나 ZMQ 대비 설정 코드 길어짐 |
| **ZeroMQ PUB/SUB** | ✅ | 브로커 불필요, 자동 재연결, 코드 간결, 멀티 구독자 지원 |
| UDP | ❌ | 패킷 손실 시 낙상 신호 누락 위험 |

## IP / 포트 정리

| 노드 | 역할 | 포트 |
|---|---|---|
| ESP32 | HTTP 서버 (MJPEG) | TCP 81 |
| Pi #1 | ZMQ 발행자 | TCP 5555 |
| Pi #2 | ZMQ 구독자 (클라이언트) | - |

세 기기 모두 같은 WiFi(LAN) 안에 있어야 함. 라우터에서 MAC 주소 기반 고정 IP 권장.
