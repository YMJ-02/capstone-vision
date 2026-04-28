"""
EdgeSafe Vision Node (Raspberry Pi #1)
- Source : XIAO ESP32S3 Sense (MJPEG over HTTP)
- Process: MediaPipe Pose -> 33 landmarks
- Output : ZeroMQ PUB on tcp://0.0.0.0:5555  (Pi #2 가 SUB로 구독)
"""

import cv2
import mediapipe as mp
import time
import numpy as np
import requests
import threading
import re
import json
import zmq
from urllib3.exceptions import ProtocolError

# ============ ESP32 스트림 설정 ============
ESP32_IP        = "192.168.0.47"
STREAM_PORT     = 81
STREAM_PATH     = "/stream"
STREAM_URL      = f"http://{ESP32_IP}:{STREAM_PORT}{STREAM_PATH}"
RECONNECT_DELAY = 2.0
HTTP_TIMEOUT    = 5.0

# ============ ZeroMQ 설정 ============
ZMQ_BIND_ADDR = "tcp://0.0.0.0:5555"   # 모든 인터페이스에서 수신
ZMQ_TOPIC     = "pose"                 # 토픽 이름

VISION_NODE_ID = "vision-pi-01"        # 다중 카메라 대비 ID
IMAGE_WIDTH    = 640
IMAGE_HEIGHT   = 480

# ============ MediaPipe Pose ============
mp_pose = mp.solutions.pose
pose = mp_pose.Pose(
    static_image_mode=False,
    model_complexity=0,
    enable_segmentation=False,
    min_detection_confidence=0.5,
    min_tracking_confidence=0.5
)
mp_drawing = mp.solutions.drawing_utils

FPS_LIMIT = 10
prev_time = 0
frame_id  = 0

# ============ 최신 프레임 공유 변수 ============
latest_frame = [None]
frame_lock   = threading.Lock()
stop_event   = threading.Event()

CONTENT_LENGTH_RE = re.compile(rb'Content-Length:\s*(\d+)', re.IGNORECASE)


def stream_reader():
    """별도 스레드에서 multipart MJPEG 스트림을 정확히 파싱."""
    while not stop_event.is_set():
        try:
            print(f"[Net] Connecting to {STREAM_URL}")
            with requests.get(STREAM_URL, stream=True, timeout=HTTP_TIMEOUT) as resp:
                if resp.status_code != 200:
                    print(f"[Net] HTTP {resp.status_code}")
                    time.sleep(RECONNECT_DELAY)
                    continue

                content_type = resp.headers.get('Content-Type', '')
                m = re.search(r'boundary=([^;\s]+)', content_type)
                if not m:
                    print(f"[Net] No boundary in Content-Type: {content_type}")
                    time.sleep(RECONNECT_DELAY)
                    continue

                boundary = b'--' + m.group(1).encode()
                print(f"[Net] Stream connected, boundary={boundary.decode()}")

                buf = b''
                for chunk in resp.iter_content(chunk_size=8192):
                    if stop_event.is_set():
                        return
                    if not chunk:
                        continue
                    buf += chunk

                    while True:
                        b_pos = buf.find(boundary)
                        if b_pos == -1:
                            break
                        hdr_start = b_pos + len(boundary)
                        hdr_end = buf.find(b'\r\n\r\n', hdr_start)
                        if hdr_end == -1:
                            break
                        headers = buf[hdr_start:hdr_end]
                        cl_match = CONTENT_LENGTH_RE.search(headers)
                        if not cl_match:
                            buf = buf[hdr_end + 4:]
                            continue
                        length = int(cl_match.group(1))
                        jpg_start = hdr_end + 4
                        jpg_end   = jpg_start + length
                        if len(buf) < jpg_end:
                            break
                        jpg = buf[jpg_start:jpg_end]
                        buf = buf[jpg_end:]
                        frame = cv2.imdecode(
                            np.frombuffer(jpg, dtype=np.uint8),
                            cv2.IMREAD_COLOR
                        )
                        if frame is not None:
                            with frame_lock:
                                latest_frame[0] = frame

                    if len(buf) > 2_000_000:
                        last = buf.rfind(boundary)
                        buf = buf[last:] if last >= 0 else buf[-100_000:]

        except (requests.exceptions.RequestException, ProtocolError) as e:
            if not stop_event.is_set():
                print(f"[Net] Error: {e}")
                time.sleep(RECONNECT_DELAY)


# ============ ZeroMQ Publisher 초기화 ============
zmq_context = zmq.Context()
publisher   = zmq_context.socket(zmq.PUB)
publisher.bind(ZMQ_BIND_ADDR)
print(f"[ZMQ] Publishing on {ZMQ_BIND_ADDR}  topic='{ZMQ_TOPIC}'")
time.sleep(0.5)  # ZMQ slow-joiner 완화

# ============ reader 스레드 시작 ============
reader_thread = threading.Thread(target=stream_reader, daemon=True)
reader_thread.start()

print("Vision Node started: Waiting for first frame...")

cv2.namedWindow('EdgeSafe Vision Node', cv2.WINDOW_NORMAL)
cv2.resizeWindow('EdgeSafe Vision Node', 640, 480)

wait_start = time.time()
while latest_frame[0] is None:
    time.sleep(0.05)
    if time.time() - wait_start > 15:
        print("[Main] First frame timeout.")
        stop_event.set()
        break

print("[Main] First frame received. Pose processing started.")

try:
    while not stop_event.is_set():
        with frame_lock:
            if latest_frame[0] is None:
                time.sleep(0.01)
                continue
            frame = latest_frame[0].copy()

        current_time = time.time()
        run_pose = (current_time - prev_time) >= (1.0 / FPS_LIMIT)

        if run_pose:
            prev_time = current_time
            frame_id += 1

            image_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            results = pose.process(image_rgb)

            if results.pose_landmarks:
                landmarks_data = [
                    {
                        "id": idx,
                        "x": round(lm.x, 4),
                        "y": round(lm.y, 4),
                        "z": round(lm.z, 4),
                        "v": round(lm.visibility, 4),
                    }
                    for idx, lm in enumerate(results.pose_landmarks.landmark)
                ]

                payload = {
                    "node_id":   VISION_NODE_ID,
                    "frame_id":  frame_id,
                    "timestamp": round(current_time, 3),
                    "image_size": [IMAGE_WIDTH, IMAGE_HEIGHT],
                    "landmarks": landmarks_data,
                }

                # ZMQ로 발행: "topic JSON" 형식
                publisher.send_string(
                    f"{ZMQ_TOPIC} {json.dumps(payload, separators=(',', ':'))}"
                )

                print(f"[{time.strftime('%H:%M:%S')}] "
                      f"frame={frame_id}  published 33 landmarks")

                mp_drawing.draw_landmarks(
                    frame, results.pose_landmarks, mp_pose.POSE_CONNECTIONS
                )

        cv2.imshow('EdgeSafe Vision Node', frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

except KeyboardInterrupt:
    print("\nInterrupted by user")
finally:
    stop_event.set()
    pose.close()
    cv2.destroyAllWindows()
    publisher.close()
    zmq_context.term()
    reader_thread.join(timeout=2)
    print("Vision Node stopped")
