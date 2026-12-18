Vehicle Dashboard — wheel_car PDR

기준: 사용자가 제공한 wheel_car.ino. 기존 v6에서 유지하는 조작 방식은 물리 다이얼 P/D/R이며, 기존 계기판 레이아웃과 외부 방향등 WAV 지원도 보존했다. 데모 없음.

1. 조작
다이얼: P/D/R (세 위치를 지정). 버튼 1 하강, 2 상승 (D만), 5 경적, 6 비상등 토글. 버튼 3/4는 주행 모드에 사용하지 않음. 십자키 왼쪽/오른쪽으로 방향지시등 토글, 해당 방향으로 충분히 조향한 후 중앙 복귀 시 자동 해제. 400ms 점등/소등. Arduino 미연결 시 실제 컨트롤러 입력에 기반한 선택 상태를 표시; 연결 시 실제 Arduino 상태 우선. 기어, 가상 속도, RPM 지표 및 거리 수신. 실제 속도/RPM 센서는 없음.

2. 실행
ZIP 전체 압축 해제. 이전 EXE 종료 후 새 VehicleDashboard.exe 실행. PDR 위치 지정 후 F2 설정에서 115200 baud, 권장 20ms 주기, 올바른 COM 선택. Arduino 없이 버튼과 다이얼 먼저 확인. 기존 스케치 대신 동봉 VehicleDashboard_Arduino/VehicleDashboard_Arduino.ino 업로드 필요. 원본 wheel_car.ino는 수정 전 상태로 남겨둠. P 위치와 가속 해제 후 연결. 처음에는 모터 전원을 분리하고 바퀴를 띄워 확인. Servo(Arduino 내장/라이브러리 매니저), Wire(기본), LiquidCrystal_I2C(init, backlight 지원 버전) 필요. LCD 0x27, 16x2 (필요 시 주소 0x3F로 변경).

3. 배선: 이번에 제공한 wheel_car.ino 기준 (예전 v6 배선과 다름)
D9 조향 서보; D11 구동 서보/ESC; D4 좌측 겸용 후미등; D5 우측 겸용 후미등; D7 HC-SR04 TRIG; D10 HC-SR04 ECHO; A4 SDA, A5 SCL LCD; 5V/GND 센서/LCD. LED 직렬 저항, 공통 접지. 별도 부저 및 후진등 핀 없음. 구동 중립 90도, 조향 130~50도, 전진/후진 출력은 wheel_car의 각도 설정을 보존. ESC 종류/중립/방향/출력 범위 실기 확인 필수. 서보/ESC 전원 사양 확인.

4. 후방 센서
원본 60cm 감속 시작, 20cm 이하 구동 중립 명령 유지. 원본의 999(응답 없음) 처리는 그대로 유지: 장애물 없음 또는 안전하다는 의미가 아니며 자동 정지가 보장되지 않는다. 후진 경고음은 PC에서 60cm 이하부터 반복, 20cm 이하 연속. 별도 부저 없음. 가상 속도 및 RPM은 출력 각도 기반 추정 지표일 뿐 물리적 측정 아님.

5. 소리
경적은 버튼 5를 30ms 이상/2회 연속 확인(해제 즉시 정지). 기본 경적은 합성음, 의도적 무음 없음. 방향등은 활성 상태 동안 WAV 반복; EXE 옆 turn_signal.wav(16bit PCM, mono/stereo 8~48kHz, 0.2~30초, 최대 16MiB) 사용 가능. 없으면 합성 기계음(0.8초 주기). 가상 RPM에 따라 단계별 합성 엔진음, 후진 거리별 합성 경고음. 단일 Windows PlaySound 채널 제약으로 경적 > 후방 경고 > 방향등 > 엔진음 우선순위, 상위 소리 종료 시 하위 소리 재개; 동시 믹싱 아님. 실제 녹음 음원은 포함하지 않음.

6. 통신
TX AA55 + <5H steering/brake/accel/buttons/POV + 55AA (14B). 버튼 하위 13비트 원본, bit13~14 다이얼 0무효 1P 2D 3R. RX 14B 에코와 BB66 + mode(int8),gear(0..2),kmh(가상),rpm(0..255),dist(uint16 LE),flags + 66BB (11B) 혼합. 기존 flags 하위 5비트 유지, bit5 armed, bit6 reverse output, bit7 수정 버전 식별. PC는 수정 버전의 상태 패킷이 오기 전 무효 모드만 보낸다. 예전 v4~v6 및 수정 전 wheel_car와 호환되지 않는다. 펌웨어는 최초 P+가속 해제로 허용, P 또는 모드 변경 즉시 중립, D/R 적용 전 가속 해제 및 500ms 중립, 500ms 무수신 즉시 중립 및 재허용 요구. 실제 정차 센서 없음; 물리적 정차 확인 필요. 프레임에 CRC는 없음.

7. 검증 및 소스
pdr_patch.py, dashboard_ui.py, dashboard_patch.py, rebuild.py. python rebuild.py 원본_WheelMonitor.exe VehicleDashboard.exe. python tests/test_pc.py; g++ -std=c++17 -Itests tests/test_firmware.cpp -o test_firmware && ./test_firmware. Python 구문 검사, 혼합 패킷 분할 테스트, PDR/변속/방향등/후방 정지/타임아웃 호스트 C++ 테스트, EXE 내부 구조 검증 통과. Windows 실행/오디오/실제 컨트롤러/Arduino AVR 컴파일 및 실차 주행 미검증. 
