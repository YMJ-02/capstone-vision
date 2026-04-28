"""
EdgeSafe AI Node (Raspberry Pi #2)
- Subscribe to vision node's pose landmark stream
- 받은 좌표를 콘솔에 찍는 데모. 여기에 낙상 분류 모델 로직을 붙이면 됨.
"""

import zmq
import json
import time

# ============ 설정 ============
VISION_PI_IP   = "192.168.0.XX"   # <-- Pi #1 의 IP로 변경 (시리얼/ifconfig로 확인)
VISION_PI_PORT = 5555
ZMQ_TOPIC      = "pose"

# ============ ZMQ Subscriber ============
context = zmq.Context()
subscriber = context.socket(zmq.SUB)
subscriber.connect(f"tcp://{VISION_PI_IP}:{VISION_PI_PORT}")
subscriber.setsockopt_string(zmq.SUBSCRIBE, ZMQ_TOPIC)

# 1초 안에 메시지 안 오면 None 반환 (블로킹 방지)
subscriber.setsockopt(zmq.RCVTIMEO, 1000)

print(f"[SUB] Connected to tcp://{VISION_PI_IP}:{VISION_PI_PORT}")
print(f"[SUB] Subscribed to topic='{ZMQ_TOPIC}'")
print(f"[SUB] Waiting for messages...")

last_frame_id = -1
recv_count = 0
start_time = time.time()

try:
    while True:
        try:
            msg = subscriber.recv_string()
        except zmq.Again:
            print("[SUB] No message in 1s")
            continue

        # 형식: "pose {json}"
        topic, _, payload_str = msg.partition(' ')
        payload = json.loads(payload_str)

        # 프레임 드롭 감지
        fid = payload['frame_id']
        if last_frame_id >= 0 and fid != last_frame_id + 1:
            dropped = fid - last_frame_id - 1
            print(f"  ! Dropped {dropped} frame(s) (jumped {last_frame_id} -> {fid})")
        last_frame_id = fid

        # ============ 여기에 낙상 분류 로직 작성 ============
        # 예시: 코 좌표(0번)와 엉덩이 중점(23, 24번 평균) 출력
        landmarks = {lm['id']: lm for lm in payload['landmarks']}
        nose       = landmarks[0]
        hip_left   = landmarks[23]
        hip_right  = landmarks[24]
        hip_center_y = (hip_left['y'] + hip_right['y']) / 2

        recv_count += 1
        elapsed = time.time() - start_time
        fps = recv_count / elapsed if elapsed > 0 else 0

        print(f"frame={fid:5d}  ts={payload['timestamp']:.2f}  "
              f"nose_y={nose['y']:.3f}  hip_y={hip_center_y:.3f}  "
              f"recv_fps={fps:.1f}")

        # TODO: landmarks 시계열을 윈도우(예: 최근 1초=10프레임)로 모아서
        #       낙상 분류 모델에 입력 -> 결과를 다시 발행하거나 앱으로 전송

except KeyboardInterrupt:
    print("\n[SUB] Stopped by user")
finally:
    subscriber.close()
    context.term()
