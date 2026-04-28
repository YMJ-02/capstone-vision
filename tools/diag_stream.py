"""
diag3 - SOI/EOI 마커 카운트 + 데이터 형식 진단
"""
import socket
import sys

ESP32_IP   = "192.168.0.47"
ESP32_PORT = 81

request = (
    "GET /stream HTTP/1.1\r\n"
    f"Host: {ESP32_IP}:{ESP32_PORT}\r\n"
    "Connection: close\r\n"
    "\r\n"
).encode()

print("Connecting...")
s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
s.settimeout(10)
s.connect((ESP32_IP, ESP32_PORT))
s.sendall(request)

print("Reading 500KB...")
data = b''
while len(data) < 500_000:
    chunk = s.recv(16384)
    if not chunk:
        break
    data += chunk
    sys.stdout.write(f"\rReceived {len(data)} bytes")
    sys.stdout.flush()
s.close()
print()
print(f"Total: {len(data)} bytes\n")


def find_all(buf, marker):
    positions = []
    i = 0
    while True:
        p = buf.find(marker, i)
        if p == -1:
            break
        positions.append(p)
        i = p + 1
    return positions


soi = find_all(data, b'\xff\xd8')
eoi = find_all(data, b'\xff\xd9')

print(f"SOI (FF D8) count: {len(soi)}")
print(f"EOI (FF D9) count: {len(eoi)}")
print(f"First 10 SOI positions: {soi[:10]}")
print(f"First 10 EOI positions: {eoi[:10]}")

# HTTP 응답 헤더 끝 위치 찾기 (\r\n\r\n)
hdr_end = data.find(b'\r\n\r\n')
print(f"\nHTTP header ends at byte: {hdr_end}")
if hdr_end != -1:
    print("--- HTTP response headers ---")
    print(data[:hdr_end].decode('latin1'))
    print("--- end headers ---")

# 첫 EOI 직후 200바이트 (boundary/헤더 형태인지 확인)
if eoi:
    after = data[eoi[0]+2:eoi[0]+2+300]
    print(f"\n300 bytes right after first EOI (pos {eoi[0]+2}):")
    printable = ''.join(c if 32 <= ord(c) < 127 else '.' for c in after.decode('latin1'))
    print(f"ASCII: {printable}")
    print(f"Hex(first 60): {after[:60].hex()}")

# 첫 SOI 직전 200바이트 (스트림 시작부 헤더 확인)
if soi:
    before_soi = data[max(0, soi[0]-200):soi[0]]
    print(f"\n200 bytes right BEFORE first SOI (pos {soi[0]-200} ~ {soi[0]}):")
    printable = ''.join(c if 32 <= ord(c) < 127 else '.' for c in before_soi.decode('latin1'))
    print(f"ASCII: {printable}")

print(f"\nDone.")
