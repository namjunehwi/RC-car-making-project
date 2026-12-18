// Racing wheel RC car (Arduino Uno + HC-06 / B28090W Bluetooth 9600bps)
// Packet: [0xAA 0x55][10-byte payload][0x55 0xAA]
// Payload: five little-endian uint16_t values
//   steering, brake, accelerator, buttons, POV
//
// 소리(엔진/클락션/후진 삐삐)는 PC에서 재생합니다. 이 코드는 상태 프레임을
//   [0xBB 0x66][mode,gear,kmh,rpm,dist(2B),flags][0x66 0xBB] 로 PC에 보냅니다.
//
// [HC-06 / B28090W 무선 배선 (9600bps 기준)]
//   모듈 +5V -> Arduino 5V
//   모듈 GND -> Arduino GND
//   모듈 TX  -> Arduino D0 (RX)
//   모듈 RX  -> Arduino D1 (TX) [1kΩ + 2kΩ 전압 분배 저항 거쳐 연결]
//   ※ 스케치 업로드 시에는 반드시 D0, D1 선을 뽑고 업로드하세요.
//
// 필요 라이브러리: Servo (기본 내장), LiquidCrystal_I2C (라이브러리 매니저에서 설치)

#include <Servo.h>
#include <Wire.h>
#include <LiquidCrystal_I2C.h>

// ===================== 핀 설정 =====================
const uint8_t PIN_STEER     = 9;   // 조향 서보
const uint8_t PIN_SPEED     = 11;  // 구동 (기존 speed 서보/ESC)
const uint8_t PIN_LED_LEFT  = 4;   // 좌측 후미등 (브레이크 + 좌측 방향지시등 겸용)
const uint8_t PIN_LED_RIGHT = 5;   // 우측 후미등 (브레이크 + 우측 방향지시등 겸용)
// 전면 LED (깜빡이/비상등 전용, 후진(R)에서는 꺼짐)
// 주의: 0, 1번 핀은 시리얼(블루투스/PC 통신) 핀이므로 LED를 연결하지 마세요.
const uint8_t PIN_FRONT_LEFT  = 2;   // 전면 좌측 LED
const uint8_t PIN_FRONT_RIGHT = 3;   // 전면 우측 LED
// 문 서보
const uint8_t PIN_DOOR      = 6;
const int DOOR_CLOSED_ANGLE = 0;
const int DOOR_OPEN_ANGLE   = 45;
const float DOOR_SPEED_DPS  = 80.0;   // 문 움직이는 속도(도/초). 더 느리게 하려면 값을 줄이세요
// 후방 카메라 가림막 서보 (R 모드에서 자동 열림, 그 외 자동 닫힘)
const uint8_t PIN_CAM_COVER      = 12;
const int CAM_COVER_CLOSED_ANGLE = 150;     // 가림막 닫힘 각도 (직접 조정하세요)
const int CAM_COVER_OPEN_ANGLE   = 45;    // 가림막 열림 각도 (직접 조정하세요)
const float CAM_COVER_SPEED_DPS  = 120.0; // 움직이는 속도(도/초). 즉시 여닫으려면 값을 크게 높이세요
const uint8_t PIN_TRIG      = 7;   // 초음파 센서 (HC-SR04, 후방)
const uint8_t PIN_ECHO      = 10;
// LCD: I2C 16x2 (SDA=A4, SCL=A5), 주소가 안 맞으면 0x3F로 변경
LiquidCrystal_I2C lcd(0x27, 16, 2);

// ===================== 버튼 / 입력 매핑 =====================
const uint8_t BTN_GEAR_DOWN = 1;   // 기어 내리기 (D 모드)
const uint8_t BTN_GEAR_UP   = 2;   // 기어 올리기 (D 모드)
const uint8_t BTN_AUTO      = 9;   // D 모드에서 자동 변속 켜기
const uint8_t BTN_MANUAL    = 10;  // 자동 변속 끄고 수동으로
// PDR: buttons bit13..14 = 1 P, 2 D, 3 R; 0 invalid. Buttons 3/4 unused.
// 클락션(버튼 5)은 PC의 휠 모니터가 직접 처리합니다.
const uint8_t BTN_HAZARD    = 6;   // 비상깜빡이 토글
const uint8_t BTN_DOOR      = 13;  // 문 열기/닫기 토글 (기본 닫힘)
const uint16_t POV_LEFT  = 27000;  // 십자키 왼쪽 = 좌측 방향지시등
const uint16_t POV_RIGHT = 9000;   // 십자키 오른쪽 = 우측 방향지시등

// ===================== 조향 =====================
const uint16_t STEER_CENTER = 32768;
const int STEER_ANGLE_LEFT  = 130;   // 핸들 최대 좌 -> 서보 각도 (이 차는 좌=130)
const int STEER_ANGLE_RIGHT = 50;    // 핸들 최대 우 -> 서보 각도 (우=50, 중앙 90)
const bool STEER_HIGH_IS_RIGHT = true;  // 핸들 값이 클수록 오른쪽이면 true
// 방향지시등 자동 해제: 신호 방향으로 ENTER 이상 돌린 뒤 EXIT 이내로 복귀하면 꺼짐
const long TURN_ENTER = 12000;
const long TURN_EXIT  = 5000;
const unsigned long BLINK_MS = 400;

// ===================== 주행 및 변속 설정 =====================
float curSpeed = 90;                 // 현재 출력 각도 (90 = 정지)
unsigned long lastUpdate = 0;

// R 모드 기본 가·감속률
const float ACCEL_RATE = 60.0;
const float DECEL_RATE = 15.0;

// D 모드 크리핑 및 기어별 가·감속 설정
const int CREEP_ANGLE = 84;                        // D 모드 엑셀 미입력 시 크리핑 목표 각도 (약 8 km/h)
const float ACCEL_BY_GEAR[3] = {60.0, 42.0, 28.0}; // 1·2·3단 기본 가속률 (고단일수록 완만)
const float DECEL_BY_GEAR[3] = {22.0, 15.0, 10.0}; // 1·2·3단 엔진 브레이크 감속률 (저단일수록 강함)

const float BRAKE_RATE_MIN = 25.0;
const float BRAKE_RATE_MAX = 150.0;
const uint16_t BRAKE_DEADZONE = 1500;
const int REVERSE_MIN_ANGLE = 95;
const int REVERSE_MAX_ANGLE = 105;
const bool ESC_REVERSED = true;      // true: ESC로 나가는 속도 각도를 90 기준으로 반전

int gear = 0;
// 전체 최대 출력(편차 30, 각도 60) 기준:
// 1단: 0~40% (90~78), 2단: 30~70% (81~69), 3단: 60~100% (72~60)
int geari[2][3] = {{90, 81, 72}, {78, 69, 60}};

int mode = 0; // 0: P, -1: R, 1: D
bool armed = false;
unsigned long neutralSince = 0;
const unsigned long MODE_NEUTRAL_MS = 500;
const uint16_t ACCEL_RELEASE = 1535;
const float SPEED_SCALE = 2.0;       // LCD 표시용 가상 속도: 편차 1도당 km/h
const unsigned long LINK_TIMEOUT_MS = 500; // 패킷이 이 시간 끊기면 안전 정지

// ===================== 후진 센서 / PC 상태 전송 =====================
// 9600bps(초당 960바이트) 대역폭 내에서 송신 버퍼 밀림을 방지하기 위해 60ms 간격으로 전송
const unsigned long STATUS_INTERVAL_MS = 60;

const int STOP_DIST_CM = 20;   // 후진 중 이 거리 이하면 자동 정지
const int SLOW_DIST_CM = 60;   // 이 거리부터 STOP까지 후진 속도를 점점 줄임

int distCm = 999;
unsigned long lastDistMs = 0;
unsigned long lastStatusMs = 0;
float rpm = 0.0;                   // 0.0 ~ 1.0

// ===================== 상태 변수 =====================
Servo steerServo;
Servo speed;
Servo doorServo;
Servo camCoverServo;
bool doorOpen = false;
bool prevDoor = false;
float doorAngle = DOOR_CLOSED_ANGLE;         // 현재 문 각도 (목표를 향해 천천히 이동)
float camCoverAngle = CAM_COVER_CLOSED_ANGLE; // 현재 카메라 가림막 각도

int signalDir = 0;          // -1 좌, 0 꺼짐, 1 우
bool signalTurned = false;
bool hazard = false;
bool prevGearUp = false, prevGearDown = false, prevAuto = false, prevManual = false;
bool autoGear = false;               // 자동 변속 중 (기본은 수동, P/R로 가면 다시 수동)
unsigned long lastShiftMs = 0;
const unsigned long AUTO_SHIFT_MIN_MS = 700;   // 자동 변속 최소 간격
const float AUTO_UP_RATIO = 0.90;    // 현재 기어 최대 속도의 이 비율에 닿고 엑셀을 많이 밟으면 올림
const uint16_t AUTO_UP_ACCEL = 55000;          // 엑셀이 이 값 이상(약 84%)일 때만 올림
const float SHIFT_UP_MIN_RATIO = 0.60;   // 수동: 현재 기어 최대 속도의 이 비율 이상이어야 올릴 수 있음
const unsigned long SHIFT_DIP_MS = 300;  // 상향 변속 직후 동력이 잠깐 끊겨 속도가 줄어드는 시간
const float SHIFT_DIP_KEEP = 0.75;       // 변속 순간 속도의 이 비율까지 줄었다가 다시 가속
const unsigned long SHIFT_BLOCK_MSG_MS = 1200;  // 변속이 막혔을 때 LCD에 NO SHIFT 표시 시간
unsigned long shiftUntil = 0;            // 이 시각까지 변속 직후 감속 구간
float shiftDev = 0;                      // 변속 순간의 속도(각도 편차)
unsigned long shiftBlockedUntil = 0;
const float AUTO_DOWN_RATIO = 0.70;  // 속도가 한 단계 아래 기어 최대 속도의 이 비율보다 낮으면 내림
bool prevHazard = false, prevPovLeft = false, prevPovRight = false;
int lastSteerAngle = -1;
unsigned long lastLcdMs = 0;
char lastLine0[17] = "";
char lastLine1[17] = "";

// ===================== 패킷 수신 (HC-06 9600bps / USB 공통 UART) =====================
constexpr uint8_t START_MARKER[2] = {0xAA, 0x55};
constexpr uint8_t END_MARKER[2] = {0x55, 0xAA};
constexpr size_t PAYLOAD_SIZE = 10;

enum class ReceiveState : uint8_t {
  WaitForStartFirst,
  WaitForStartSecond,
  ReadPayload,
  WaitForEndFirst,
  WaitForEndSecond
};

ReceiveState receiveState = ReceiveState::WaitForStartFirst;
uint8_t payload[PAYLOAD_SIZE];
size_t payloadIndex = 0;

uint16_t receivedSteer = STEER_CENTER;
uint16_t receivedBrakePedal = 0;
uint16_t receivedAcceleratorPedal = 0;
uint16_t receivedButtons = 0;
uint16_t receivedPov = 0xFFFF;
bool gotPacket = false;
unsigned long lastPacketMs = 0;

uint16_t readUint16LE(const uint8_t* data) {
  return static_cast<uint16_t>(data[0]) |
         (static_cast<uint16_t>(data[1]) << 8);
}

void decodePayload() {
  receivedSteer = readUint16LE(&payload[0]);
  receivedBrakePedal = readUint16LE(&payload[2]);
  receivedAcceleratorPedal = readUint16LE(&payload[4]);
  receivedButtons = readUint16LE(&payload[6]);
  receivedPov = readUint16LE(&payload[8]);
  gotPacket = true;
  lastPacketMs = millis();
}

void returnPacket() {
  Serial.write(START_MARKER, 2);
  Serial.write(payload, PAYLOAD_SIZE);
  Serial.write(END_MARKER, 2);
}

bool isButtonPressed(uint8_t buttonNumber) {
  if (buttonNumber < 1 || buttonNumber > 13) {
    return false;
  }
  return (receivedButtons & (1U << (buttonNumber - 1))) != 0;
}

void receiveByte(uint8_t value) {
  switch (receiveState) {
    case ReceiveState::WaitForStartFirst:
      if (value == START_MARKER[0]) {
        receiveState = ReceiveState::WaitForStartSecond;
      }
      break;

    case ReceiveState::WaitForStartSecond:
      if (value == START_MARKER[1]) {
        payloadIndex = 0;
        receiveState = ReceiveState::ReadPayload;
      } else if (value != START_MARKER[0]) {
        receiveState = ReceiveState::WaitForStartFirst;
      }
      break;

    case ReceiveState::ReadPayload:
      payload[payloadIndex++] = value;
      if (payloadIndex == PAYLOAD_SIZE) {
        receiveState = ReceiveState::WaitForEndFirst;
      }
      break;

    case ReceiveState::WaitForEndFirst:
      if (value == END_MARKER[0]) {
        receiveState = ReceiveState::WaitForEndSecond;
      } else if (value == START_MARKER[0]) {
        receiveState = ReceiveState::WaitForStartSecond;
      } else {
        receiveState = ReceiveState::WaitForStartFirst;
      }
      break;

    case ReceiveState::WaitForEndSecond:
      if (value == END_MARKER[1]) {
        decodePayload();
        returnPacket();
        receiveState = ReceiveState::WaitForStartFirst;
      } else if (value == START_MARKER[0]) {
        receiveState = ReceiveState::WaitForStartSecond;
      } else {
        receiveState = ReceiveState::WaitForStartFirst;
      }
      break;
  }
}

// ===================== 보조 함수 =====================
bool risingEdge(bool now, bool &prev) {
  bool e = now && !prev;
  prev = now;
  return e;
}

bool blinkPhase = false;

void sendStatus(int kmh, bool brakeLight) {
  bool signaling = hazard || signalDir != 0;
  uint8_t flags = (hazard ? 1 : 0) | (signalDir == -1 ? 2 : 0) |
                  (signalDir == 1 ? 4 : 0) | (brakeLight ? 8 : 0) |
                  ((signaling && blinkPhase) ? 16 : 0) | (armed ? 32 : 0) |
                  ((curSpeed > 90.0) ? 64 : 0) | 128; // PDR protocol marker
  uint16_t dist = (distCm < 0 || distCm > 999) ? 999 : (uint16_t)distCm;
  if (kmh > 255) kmh = 255;
  uint8_t rpm255 = (uint8_t)(rpm * 255.0);
  uint8_t frame[11] = {
    0xBB, 0x66,
    (uint8_t)(int8_t)mode, (uint8_t)(gear | (autoGear ? 0x40 : 0)), (uint8_t)kmh, rpm255,
    (uint8_t)(dist & 0xFF), (uint8_t)(dist >> 8), flags,
    0x66, 0xBB
  };
  Serial.write(frame, sizeof(frame));
}

int readDistanceCm() {
  digitalWrite(PIN_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);
  unsigned long d = pulseIn(PIN_ECHO, HIGH, 8000UL);  // 약 1.3m까지
  if (d == 0) return 999;
  return (int)(d * 0.0343 / 2.0);
}

void updateLcd(unsigned long now, int kmh, bool blinkOn) {
  if (now - lastLcdMs < 150) return;
  lastLcdMs = now;

  char modeCh = (mode == 0) ? 'P' : (mode == -1 ? 'R' : 'D');
  char line0[24];
  char line1[24];

  if (mode == 1) snprintf(line0, sizeof(line0), autoGear ? "%c AG%d %3d km/h" : "%c G%d  %3d km/h", modeCh, gear + 1, kmh);
  else           snprintf(line0, sizeof(line0), "%c --  %3d km/h", modeCh, kmh);

  memset(line1, ' ', 16);
  line1[16] = '\0';
  char mid[16] = "";
  if (hazard) snprintf(mid, sizeof(mid), "HAZARD");
  else if (mode == 1 && now < shiftBlockedUntil) snprintf(mid, sizeof(mid), "NO SHIFT");
  else if (mode == -1) {
    if (distCm < 200) snprintf(mid, sizeof(mid), "REAR %3dcm", distCm);
    else snprintf(mid, sizeof(mid), "REAR ---cm");
  }
  memcpy(&line1[3], mid, strlen(mid));
  if (blinkOn && (hazard || signalDir == -1)) line1[0] = '<';
  if (blinkOn && (hazard || signalDir == 1))  line1[15] = '>';

  size_t n = strlen(line0);
  while (n < 16) line0[n++] = ' ';
  line0[16] = '\0';

  if (strcmp(line0, lastLine0) != 0) {
    lcd.setCursor(0, 0);
    lcd.print(line0);
    strcpy(lastLine0, line0);
  }
  if (strcmp(line1, lastLine1) != 0) {
    lcd.setCursor(0, 1);
    lcd.print(line1);
    strcpy(lastLine1, line1);
  }
}

void setup() {
  // HC-06 기본 통신 속도(9600bps)에 맞춤
  Serial.begin(9600);
  steerServo.attach(PIN_STEER);
  speed.attach(PIN_SPEED);
  speed.write(90);                              // ESC는 켜질 때 중립 신호가 필요
  doorServo.attach(PIN_DOOR);
  doorServo.write(DOOR_CLOSED_ANGLE);           // 기본은 닫힘
  camCoverServo.attach(PIN_CAM_COVER);
  camCoverServo.write(CAM_COVER_CLOSED_ANGLE);  // 후방 카메라 가림막 기본 닫힘
  steerServo.write((STEER_ANGLE_LEFT + STEER_ANGLE_RIGHT) / 2);

  pinMode(PIN_LED_LEFT, OUTPUT);
  pinMode(PIN_LED_RIGHT, OUTPUT);
  pinMode(PIN_FRONT_LEFT, OUTPUT);
  pinMode(PIN_FRONT_RIGHT, OUTPUT);
  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);

  lcd.init();
  lcd.backlight();
  Wire.setClock(400000);

  lastUpdate = millis();
}

void loop() {
  while (Serial.available() > 0) {
    receiveByte(static_cast<uint8_t>(Serial.read()));
  }

  unsigned long now = millis();

  // 블루투스/시리얼 패킷이 끊기면 안전하게 정지
  bool linkOk = gotPacket && (now - lastPacketMs) < LINK_TIMEOUT_MS;
  uint16_t steer = linkOk ? receivedSteer : STEER_CENTER;
  uint16_t brake_pedal = linkOk ? receivedBrakePedal : 65535;
  uint16_t accelerator_pedal = linkOk ? receivedAcceleratorPedal : 0;
  uint16_t pov = linkOk ? receivedPov : 0xFFFF;
  if (!linkOk) receivedButtons = 0;

  // dt 계산
  float dt = (now - lastUpdate) / 1000.0;
  lastUpdate = now;

  uint8_t dial = linkOk ? ((receivedButtons >> 13) & 3) : 0;
  bool released = accelerator_pedal <= ACCEL_RELEASE;
  if (!linkOk || dial == 0) {
    armed = false; mode = 0; curSpeed = 90; neutralSince = now;
    gear = 0; hazard = false; signalDir = 0; signalTurned = false;
  } else if (!armed) {
    mode = 0; curSpeed = 90; neutralSince = now;
    if (dial == 1 && released) armed = true;
  }
  int requested = dial == 2 ? 1 : dial == 3 ? -1 : 0;
  if (armed && requested != mode) {
    if (mode != 0) { mode = 0; curSpeed = 90; neutralSince = now; }
    if (requested != 0 && released && now - neutralSince >= MODE_NEUTRAL_MS) mode = requested;
  }
  if (accelerator_pedal <= ACCEL_RELEASE) accelerator_pedal = 0;
  if (!armed) { accelerator_pedal = 0; brake_pedal = 65535; }
  if (dt > 0.05f) dt = 0.05f;

  // ---------- 기어 / 모드 ----------
  bool autoOnEdge = risingEdge(isButtonPressed(BTN_AUTO), prevAuto);
  bool autoOffEdge = risingEdge(isButtonPressed(BTN_MANUAL), prevManual);
  if (mode != 1) {
    autoGear = false;
  } else {
    if (autoOnEdge) autoGear = true;
    if (autoOffEdge) autoGear = false;
  }

  bool gearUpEdge = risingEdge(isButtonPressed(BTN_GEAR_UP), prevGearUp);
  bool gearDownEdge = risingEdge(isButtonPressed(BTN_GEAR_DOWN), prevGearDown);
  if (mode == 1) {
    if (autoGear) {
      float devNow = fabs(curSpeed - 90);
      float maxDevNow = 90 - geari[1][gear];
      if (now - lastShiftMs >= AUTO_SHIFT_MIN_MS) {
        if (gear < 2 && accelerator_pedal >= AUTO_UP_ACCEL && devNow >= AUTO_UP_RATIO * maxDevNow) {
          gear++; lastShiftMs = now; shiftUntil = now + SHIFT_DIP_MS; shiftDev = devNow;
        } else if (gear > 0 && devNow < AUTO_DOWN_RATIO * (90 - geari[1][gear - 1])) {
          gear--; lastShiftMs = now; shiftUntil = now + SHIFT_DIP_MS; shiftDev = devNow;
        }
      }
    } else {
      // 수동 변속:
      // - 기어 업: 현재 단 최대 속도의 일정 비율(SHIFT_UP_MIN_RATIO) 이상이어야 변속 허용
      // - 기어 다운: 속도 상한 제한 없이 즉시 변속하며, 내린 단의 최대 출력을 넘으면 즉시 낮춤
      float devNow = fabs(curSpeed - 90);
      if (gearUpEdge && gear < 2) {
        if (devNow >= SHIFT_UP_MIN_RATIO * (90 - geari[1][gear])) {
          gear++; lastShiftMs = now; shiftUntil = now + SHIFT_DIP_MS; shiftDev = devNow;
        } else {
          shiftBlockedUntil = now + SHIFT_BLOCK_MSG_MS;
        }
      }
      if (gearDownEdge && gear > 0) {
        gear--;
        lastShiftMs = now;
        shiftUntil = 0;  // 하향 변속 시 출력 공백 없이 즉시 반영
        if (curSpeed < geari[1][gear]) {
          curSpeed = geari[1][gear];  // 예: 3단 최대(60)에서 2단으로 내리면 즉시 2단 최대(69)로 하강
        }
      }
    }
  }

  // ---------- 조향 ----------
  int steerAngle = map(steer, 0, 65535, STEER_ANGLE_LEFT, STEER_ANGLE_RIGHT);
  if (steerAngle != lastSteerAngle) {
    steerServo.write(steerAngle);
    lastSteerAngle = steerAngle;
  }

  // ---------- 방향지시등 / 비상깜빡이 ----------
  if (risingEdge(isButtonPressed(BTN_HAZARD), prevHazard)) hazard = !hazard;
  if (risingEdge(pov == POV_LEFT, prevPovLeft)) {
    signalDir = (signalDir == -1) ? 0 : -1;
    signalTurned = false;
  }
  if (risingEdge(pov == POV_RIGHT, prevPovRight)) {
    signalDir = (signalDir == 1) ? 0 : 1;
    signalTurned = false;
  }
  if (signalDir != 0) {
    long steerDelta = (long)steer - (long)STEER_CENTER;
    if (!STEER_HIGH_IS_RIGHT) steerDelta = -steerDelta;
    long turned = signalDir * steerDelta;
    if (turned > TURN_ENTER) {
      signalTurned = true;
    } else if (signalTurned && turned < TURN_EXIT) {
      signalDir = 0;
      signalTurned = false;
    }
  }
  if (!linkOk || !dial) { hazard = false; signalDir = 0; signalTurned = false; }
  bool blinkOn = ((now / BLINK_MS) % 2) == 0;
  blinkPhase = blinkOn;

  // ---------- 후방 장애물 (R 모드) ----------
  if (mode == -1) {
    if (now - lastDistMs >= 80) {
      lastDistMs = now;
      distCm = readDistanceCm();
    }
  } else {
    distCm = 999;
    lastDistMs = now - 80;
  }

  // ---------- 목표 각도 / 속도 (크리핑 포함) ----------
  int target = 90;
  if (mode == 1) {
    if (accelerator_pedal != 0) {
      target = map(accelerator_pedal, 0, 65535, geari[0][gear], geari[1][gear]);
    } else {
      target = CREEP_ANGLE;  // D 모드에서 엑셀을 떼면 정지(90) 대신 크리핑 속도로 감속·유지
    }
  } else if (mode == -1 && accelerator_pedal != 0) {
    target = map(accelerator_pedal, 0, 65535, REVERSE_MIN_ANGLE, REVERSE_MAX_ANGLE);
  }
  // mode == 0 (P): 항상 정지(90)

  // 상향 변속 직후: 동력이 잠깐 끊겨 속도가 줄었다가 새 기어로 다시 가속
  if (mode == 1 && now < shiftUntil) {
    float dipTarget = shiftDev * SHIFT_DIP_KEEP;
    if (fabs(target - 90) > dipTarget) target = 90 - (int)dipTarget;
  }

  // 후진 중 장애물이 가까우면 감속, STOP_DIST_CM 이하면 즉시 정지
  if (mode == -1 && distCm <= STOP_DIST_CM) {
    target = 90;
    curSpeed = 90;
  } else if (mode == -1 && distCm < SLOW_DIST_CM) {
    float ratio = (float)(distCm - STOP_DIST_CM) / (SLOW_DIST_CM - STOP_DIST_CM);
    target = 90 + (int)((target - 90) * ratio);
  }

  float brakeRatio = 0.0;
  if (brake_pedal > BRAKE_DEADZONE) {
    brakeRatio = (float)(brake_pedal - BRAKE_DEADZONE) / (65535 - BRAKE_DEADZONE);
    brakeRatio = brakeRatio * brakeRatio;
  }

  if (mode == 0) {
    curSpeed = 90;
  } else if (brakeRatio > 0.0) {
    // 브레이크를 밟으면 크리핑을 이기고 0 km/h(90)까지 완전 정지
    float brakeRate = BRAKE_RATE_MIN + (BRAKE_RATE_MAX - BRAKE_RATE_MIN) * brakeRatio;
    if (curSpeed < 90) {
      curSpeed += brakeRate * dt;
      if (curSpeed > 90) curSpeed = 90;
    } else if (curSpeed > 90) {
      curSpeed -= brakeRate * dt;
      if (curSpeed < 90) curSpeed = 90;
    }
  } else {
    bool isAccelerating = fabs(target - 90) > fabs(curSpeed - 90);
    float rate;
    if (mode == 1) {
      rate = isAccelerating ? ACCEL_BY_GEAR[gear] : DECEL_BY_GEAR[gear];
      // 다운시프팅 없이 고단(2·3단)의 최소 출력 구간보다 느린 상태에서 재가속 시 토크 부족 반영
      if (isAccelerating && curSpeed > geari[0][gear]) {
        rate *= 0.45f;
      }
    } else {
      rate = isAccelerating ? ACCEL_RATE : DECEL_RATE;
    }

    if (target < curSpeed) {
      curSpeed -= rate * dt;
      if (curSpeed < target) curSpeed = target;
    } else if (target > curSpeed) {
      curSpeed += rate * dt;
      if (curSpeed > target) curSpeed = target;
    }
  }

  // D 모드에서는 어떤 경우에도 현재 기어의 최대 출력(geari[1][gear])을 초과하지 않음
  if (mode == 1 && curSpeed < geari[1][gear]) {
    curSpeed = geari[1][gear];
  }

  speed.write(ESC_REVERSED ? 180 - (int)curSpeed : (int)curSpeed);

  // ---------- 브레이크등 (브레이크 밟거나 후진 중) ----------
  bool brakeLight = linkOk && dial && ((brake_pedal > BRAKE_DEADZONE) || mode == -1);
  bool leftBlink  = hazard || signalDir == -1;
  bool rightBlink = hazard || signalDir == 1;
  digitalWrite(PIN_LED_LEFT,  leftBlink  ? blinkOn : brakeLight);
  digitalWrite(PIN_LED_RIGHT, rightBlink ? blinkOn : brakeLight);
  bool frontEnable = (mode != -1);
  digitalWrite(PIN_FRONT_LEFT,  (frontEnable && leftBlink  && blinkOn) ? HIGH : LOW);
  digitalWrite(PIN_FRONT_RIGHT, (frontEnable && rightBlink && blinkOn) ? HIGH : LOW);

  // ---------- 문 (버튼 13: 닫힘이면 열림, 열림이면 닫힘) ----------
  if (risingEdge(isButtonPressed(BTN_DOOR), prevDoor)) {
    doorOpen = !doorOpen;
  }
  {
    float doorTarget = doorOpen ? DOOR_OPEN_ANGLE : DOOR_CLOSED_ANGLE;
    float step = DOOR_SPEED_DPS * dt;
    if (doorAngle < doorTarget) { doorAngle += step; if (doorAngle > doorTarget) doorAngle = doorTarget; }
    else if (doorAngle > doorTarget) { doorAngle -= step; if (doorAngle < doorTarget) doorAngle = doorTarget; }
    doorServo.write((int)(doorAngle + 0.5f));
  }

  // ---------- 후방 카메라 가림막 (R 모드: 자동 열림 / P·D·통신 끊김: 자동 닫힘) ----------
  {
    float camTarget = (mode == -1) ? CAM_COVER_OPEN_ANGLE : CAM_COVER_CLOSED_ANGLE;
    float step = CAM_COVER_SPEED_DPS * dt;
    if (camCoverAngle < camTarget) {
      camCoverAngle += step;
      if (camCoverAngle > camTarget) camCoverAngle = camTarget;
    } else if (camCoverAngle > camTarget) {
      camCoverAngle -= step;
      if (camCoverAngle < camTarget) camCoverAngle = camTarget;
    }
    camCoverServo.write((int)(camCoverAngle + 0.5f));
  }

  // ---------- RPM (소리는 PC에서) ----------
  float dev = fabs(curSpeed - 90);
  float rpmTarget = 0.0;
  if (mode == 0) {
    rpmTarget = accelerator_pedal / 65535.0;           // P: 페달로 RPM만 올림
  } else {
    float maxDev = (mode == -1) ? (REVERSE_MAX_ANGLE - 90) : (90 - geari[1][gear]);
    rpmTarget = dev / maxDev;
  }
  if (rpmTarget > 1.0) rpmTarget = 1.0;
  float k = dt * 8.0;
  if (k > 1.0) k = 1.0;
  rpm += (rpmTarget - rpm) * k;

  // ---------- PC로 상태 전송 (소리 재생용) ----------
  int kmh = (int)(dev * SPEED_SCALE);
  if (now - lastStatusMs >= STATUS_INTERVAL_MS) {
    lastStatusMs = now;
    sendStatus(kmh, brakeLight);
  }

  // ---------- LCD ----------
  updateLcd(now, kmh, blinkOn);
}