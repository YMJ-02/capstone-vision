/*
 * EdgeSafe Vision Source Node
 * Board   : Seeed Studio XIAO ESP32S3 Sense
 * Function: WiFi MJPEG streaming server (640x480 @ ~15fps)
 * Stream  : http://<ESP32_IP>:81/stream
 *
 * Tested with:
 *   - Arduino ESP32 Boards 2.0.18-
 *   - esp32 core 3.x (3.3.8)
 *
 * Arduino IDE Settings (필수):
 *   - Board     : "XIAO_ESP32S3"
 *   - PSRAM     : "OPI PSRAM"          <-- 반드시 켜야 함
 *   - Partition : "Huge APP (3MB ...)" 권장
 *   - USB CDC On Boot : Enabled (시리얼 모니터 보려면)
 */

#include "esp_camera.h"
#include <WiFi.h>
#include "esp_http_server.h"
#include "esp_timer.h"

// ============ WiFi 설정 ============
const char* WIFI_SSID     = "YOUR_WIFI_SSID";
const char* WIFI_PASSWORD = "YOUR_WIFI_PASSWORD";

// ============ XIAO ESP32S3 Sense 카메라 핀맵 ============
#define PWDN_GPIO_NUM   -1
#define RESET_GPIO_NUM  -1
#define XCLK_GPIO_NUM   10
#define SIOD_GPIO_NUM   40
#define SIOC_GPIO_NUM   39
#define Y9_GPIO_NUM     48
#define Y8_GPIO_NUM     11
#define Y7_GPIO_NUM     12
#define Y6_GPIO_NUM     14
#define Y5_GPIO_NUM     16
#define Y4_GPIO_NUM     18
#define Y3_GPIO_NUM     17
#define Y2_GPIO_NUM     15
#define VSYNC_GPIO_NUM  38
#define HREF_GPIO_NUM   47
#define PCLK_GPIO_NUM   13

// ============ MJPEG 스트림 상수 ============
#define PART_BOUNDARY "edgesafeboundary"
static const char* _STREAM_CONTENT_TYPE =
    "multipart/x-mixed-replace;boundary=" PART_BOUNDARY;
static const char* _STREAM_BOUNDARY = "\r\n--" PART_BOUNDARY "\r\n";
static const char* _STREAM_PART =
    "Content-Type: image/jpeg\r\nContent-Length: %u\r\n"
    "X-Timestamp: %d.%06d\r\n\r\n";

httpd_handle_t stream_httpd = NULL;

// ============ 스트림 핸들러 ============
static esp_err_t stream_handler(httpd_req_t *req) {
  camera_fb_t * fb = NULL;
  esp_err_t res = ESP_OK;
  size_t _jpg_buf_len = 0;
  uint8_t * _jpg_buf = NULL;
  char part_buf[128];

  res = httpd_resp_set_type(req, _STREAM_CONTENT_TYPE);
  if (res != ESP_OK) return res;

  httpd_resp_set_hdr(req, "Access-Control-Allow-Origin", "*");
  httpd_resp_set_hdr(req, "X-Framerate", "60");

  while (true) {
    fb = esp_camera_fb_get();
    if (!fb) {
      Serial.println("Camera capture failed");
      res = ESP_FAIL;
    } else {
      if (fb->format != PIXFORMAT_JPEG) {
        bool jpeg_converted = frame2jpg(fb, 80, &_jpg_buf, &_jpg_buf_len);
        esp_camera_fb_return(fb);
        fb = NULL;
        if (!jpeg_converted) {
          Serial.println("JPEG compression failed");
          res = ESP_FAIL;
        }
      } else {
        _jpg_buf_len = fb->len;
        _jpg_buf = fb->buf;
      }
    }

    if (res == ESP_OK) {
      int64_t now_us = esp_timer_get_time();
      size_t hlen = snprintf(part_buf, 128, _STREAM_PART,
                             _jpg_buf_len,
                             (int)(now_us / 1000000),
                             (int)(now_us % 1000000));
      res = httpd_resp_send_chunk(req, part_buf, hlen);
    }
    if (res == ESP_OK) {
      res = httpd_resp_send_chunk(req, (const char *)_jpg_buf, _jpg_buf_len);
    }
    if (res == ESP_OK) {
      res = httpd_resp_send_chunk(req, _STREAM_BOUNDARY,
                                  strlen(_STREAM_BOUNDARY));
    }

    if (fb) {
      esp_camera_fb_return(fb);
      fb = NULL;
      _jpg_buf = NULL;
    } else if (_jpg_buf) {
      free(_jpg_buf);
      _jpg_buf = NULL;
    }

    if (res != ESP_OK) {
      Serial.println("Client disconnected");
      break;
    }
  }
  return res;
}

// ============ 단일 프레임 캡처 (테스트용) ============
static esp_err_t capture_handler(httpd_req_t *req) {
  camera_fb_t *fb = esp_camera_fb_get();
  if (!fb) {
    httpd_resp_send_500(req);
    return ESP_FAIL;
  }
  httpd_resp_set_type(req, "image/jpeg");
  httpd_resp_set_hdr(req, "Content-Disposition", "inline; filename=capture.jpg");
  httpd_resp_set_hdr(req, "Access-Control-Allow-Origin", "*");
  esp_err_t res = httpd_resp_send(req, (const char *)fb->buf, fb->len);
  esp_camera_fb_return(fb);
  return res;
}

// ============ 헬스체크 ============
static esp_err_t status_handler(httpd_req_t *req) {
  char buf[128];
  snprintf(buf, sizeof(buf),
           "{\"status\":\"ok\",\"ip\":\"%s\",\"rssi\":%d}",
           WiFi.localIP().toString().c_str(),
           WiFi.RSSI());
  httpd_resp_set_type(req, "application/json");
  httpd_resp_set_hdr(req, "Access-Control-Allow-Origin", "*");
  return httpd_resp_send(req, buf, strlen(buf));
}

void startCameraServer() {
  httpd_config_t config = HTTPD_DEFAULT_CONFIG();
  config.server_port = 81;
  config.ctrl_port   = 32769;
  config.max_uri_handlers = 4;

  httpd_uri_t stream_uri  = {
    .uri = "/stream",  .method = HTTP_GET, .handler = stream_handler,  .user_ctx = NULL
  };
  httpd_uri_t capture_uri = {
    .uri = "/capture", .method = HTTP_GET, .handler = capture_handler, .user_ctx = NULL
  };
  httpd_uri_t status_uri  = {
    .uri = "/status",  .method = HTTP_GET, .handler = status_handler,  .user_ctx = NULL
  };

  if (httpd_start(&stream_httpd, &config) == ESP_OK) {
    httpd_register_uri_handler(stream_httpd, &stream_uri);
    httpd_register_uri_handler(stream_httpd, &capture_uri);
    httpd_register_uri_handler(stream_httpd, &status_uri);
    Serial.println("HTTP server started on port 81");
  } else {
    Serial.println("HTTP server start failed");
  }
}

void setup() {
  Serial.begin(115200);
  Serial.setDebugOutput(false);
  delay(1000);
  Serial.println("\n[EdgeSafe Vision Source Node]");

  // ============ 카메라 설정 ============
  camera_config_t config;
  config.ledc_channel = LEDC_CHANNEL_0;
  config.ledc_timer   = LEDC_TIMER_0;
  config.pin_d0       = Y2_GPIO_NUM;
  config.pin_d1       = Y3_GPIO_NUM;
  config.pin_d2       = Y4_GPIO_NUM;
  config.pin_d3       = Y5_GPIO_NUM;
  config.pin_d4       = Y6_GPIO_NUM;
  config.pin_d5       = Y7_GPIO_NUM;
  config.pin_d6       = Y8_GPIO_NUM;
  config.pin_d7       = Y9_GPIO_NUM;
  config.pin_xclk     = XCLK_GPIO_NUM;
  config.pin_pclk     = PCLK_GPIO_NUM;
  config.pin_vsync    = VSYNC_GPIO_NUM;
  config.pin_href     = HREF_GPIO_NUM;

  // 코어 버전별 SCCB 핀 필드 이름 호환 처리
  // (2.x: pin_sscb_*  /  3.x: pin_sccb_*)
#if defined(ESP_ARDUINO_VERSION_MAJOR) && (ESP_ARDUINO_VERSION_MAJOR >= 3)
  config.pin_sccb_sda = SIOD_GPIO_NUM;
  config.pin_sccb_scl = SIOC_GPIO_NUM;
#else
  config.pin_sscb_sda = SIOD_GPIO_NUM;
  config.pin_sscb_scl = SIOC_GPIO_NUM;
#endif

  config.pin_pwdn     = PWDN_GPIO_NUM;
  config.pin_reset    = RESET_GPIO_NUM;
  config.xclk_freq_hz = 20000000;
  config.frame_size   = FRAMESIZE_VGA;        // 640x480 (라즈베리파이 측과 동일)
  config.pixel_format = PIXFORMAT_JPEG;
  config.grab_mode    = CAMERA_GRAB_LATEST;   // 항상 최신 프레임 (지연 최소화)
  config.fb_location  = CAMERA_FB_IN_PSRAM;
  config.jpeg_quality = 12;                   // 0(고품질) ~ 63(저품질)
  config.fb_count     = 2;                    // PSRAM 사용 시 2개 권장

  if (!psramFound()) {
    Serial.println("[WARN] PSRAM not found - downgrading settings");
    config.frame_size  = FRAMESIZE_QVGA;
    config.fb_location = CAMERA_FB_IN_DRAM;
    config.fb_count    = 1;
  }

  esp_err_t err = esp_camera_init(&config);
  if (err != ESP_OK) {
    Serial.printf("Camera init failed (0x%x). Halting.\n", err);
    while (true) delay(1000);
  }

  // 센서 추가 튜닝
  sensor_t * s = esp_camera_sensor_get();
  if (s) {
    s->set_framesize(s,   FRAMESIZE_VGA);
    s->set_quality(s,     12);
    s->set_brightness(s,  0);    // -2 ~ 2
    s->set_contrast(s,    0);    // -2 ~ 2
    s->set_saturation(s,  0);    // -2 ~ 2
    s->set_whitebal(s,    1);
    s->set_awb_gain(s,    1);
    s->set_exposure_ctrl(s, 1);
    s->set_aec2(s,        1);
    s->set_gain_ctrl(s,   1);

    // 카메라를 거꾸로 설치할 경우 주석 해제
    // s->set_hmirror(s, 1);
    // s->set_vflip(s,   1);
  }

  // ============ WiFi 연결 ============
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);                       // 스트리밍 안정성↑
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

  Serial.print("WiFi connecting");
  uint32_t t0 = millis();
  while (WiFi.status() != WL_CONNECTED) {
    delay(300);
    Serial.print(".");
    if (millis() - t0 > 20000) {
      Serial.println("\nWiFi connect timeout - restarting");
      ESP.restart();
    }
  }
  Serial.println();
  Serial.print("WiFi OK, IP = ");
  Serial.println(WiFi.localIP());
  Serial.print("RSSI       = ");
  Serial.println(WiFi.RSSI());

  startCameraServer();

  Serial.println();
  Serial.println("=========================================");
  Serial.print  ("  Stream  : http://"); Serial.print(WiFi.localIP()); Serial.println(":81/stream");
  Serial.print  ("  Snapshot: http://"); Serial.print(WiFi.localIP()); Serial.println(":81/capture");
  Serial.print  ("  Status  : http://"); Serial.print(WiFi.localIP()); Serial.println(":81/status");
  Serial.println("=========================================");
}

void loop() {
  // WiFi 끊김 감지 후 자동 재연결
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("WiFi lost - reconnecting");
    WiFi.reconnect();
    delay(2000);
  }
  delay(5000);
}
