# AI Node Example (Raspberry Pi #2 측)

비전 노드 (Pi #1) 가 발행하는 자세 좌표를 수신하는 **샘플 코드**.
실제 낙상 분류 로직은 이 코드를 베이스로 작성.

## 데이터 형식

자세한 명세는 [`../docs/INTERFACE.md`](../docs/INTERFACE.md) 참조.

요약:
- 프로토콜: ZeroMQ PUB/SUB
- 주소: `tcp://<Pi#1 IP>:5555`
- 토픽: `pose`
- 페이로드: JSON, MediaPipe Pose 33개 landmark

## 환경

- Raspberry Pi (또는 일반 Linux/macOS PC)
- Python 3.9+

```bash
pip install -r requirements.txt
```

## 설정

`subscriber_example.py` 상단의 IP 수정:

```python
VISION_PI_IP   = "192.168.0.50"   # Pi #1 의 IP
VISION_PI_PORT = 5555
```

Pi #1 의 IP 는 비전 담당자가 알려준 값 사용. (Pi #1 에서 `hostname -I` 첫 번째 값)

## 실행

```bash
python subscriber_example.py
```

정상 출력:
```
[SUB] Connected to tcp://192.168.0.50:5555
[SUB] Subscribed to topic='pose'
[SUB] Waiting for messages...
frame=  142  ts=1735689012.35  nose_y=0.215  hip_y=0.521  recv_fps=9.8
frame=  143  ts=1735689012.45  nose_y=0.218  hip_y=0.520  recv_fps=9.9
...
```

## 다음 단계 (낙상 분류 모델 통합)

`subscriber_example.py` 의 `# TODO:` 주석 위치에 모델 호출 로직 추가:

```python
# 시계열 윈도우 (예: 최근 10프레임)
window = collections.deque(maxlen=10)

while True:
    msg = subscriber.recv_string()
    payload = json.loads(msg.split(' ', 1)[1])
    window.append(payload['landmarks'])
    
    if len(window) == 10:
        # 윈도우를 모델 입력 형태로 변환
        features = extract_features(window)   # 직접 구현
        prediction = model.predict(features)  # 모델 추론
        
        if prediction == 'fall':
            # 앱으로 알림 전송
            send_alert_to_app(payload['timestamp'])
```

설계 힌트는 [`../docs/INTERFACE.md`](../docs/INTERFACE.md) 의 "낙상 분류 설계 힌트" 섹션 참조.

## 디버깅

**메시지가 안 옴**:
1. Pi #1 비전 노드가 동작 중인지 확인 (콘솔에 `published 33 landmarks` 흐르는지)
2. `ping <Pi#1 IP>` 가 되는지 확인
3. 같은 WiFi 인지 확인
4. Pi #1 에서 5555 포트 LISTEN 중인지: `ss -tlnp | grep 5555`

**한 번 받고 멈춤**:
- 카메라 앞에 사람이 안 보임. Pose 미검출 시 비전 노드는 발행 안 함.
- 사람이 다시 들어오면 자동으로 메시지 재개.

**`zmq.Again` 또는 timeout**:
- `subscriber_example.py` 의 `subscriber.setsockopt(zmq.RCVTIMEO, 1000)` 때문.
- 1초간 메시지 없으면 출력만 찍고 계속 대기. 비정상 상황 아님.
