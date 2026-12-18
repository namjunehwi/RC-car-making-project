VehicleDashboard + 후면카메라 (계기판의 '후방 센서' 칸 안에 표시)

[파일]
VehicleDashboard_cam.py   원본 모니터 + PDR + 계기판 + 후면카메라를 한 파일로 합친 실행 파일(스크립트)
build_cam_exe.bat         위 파일을 VehicleDashboard_Cam.exe 로 만드는 스크립트 (기존 VehicleDashboard.exe 는 건드리지 않음)
camera_patch.py           후면카메라 부분의 원본 소스
make_dashboard_cam.py     VehicleDashboard_cam.py 를 다시 만들 때 사용 (python make_dashboard_cam.py)
wheel_monitor_original.py 원본 WCL-INU 모니터 소스 (MIT 라이선스 저장소의 원본 그대로)

[실행]
1) 한 번만:  py -m pip install pyserial numpy opencv-python sounddevice
2) 실행:     py VehicleDashboard_cam.py      (또는 build_cam_exe.bat 으로 exe 만들기)
   아두이노는 VehicleDashboard_Arduino 폴더의 .ino 를 업로드해서 사용.

[카메라 사용]
- 위쪽 줄: [후면카메라] 체크 / [항상 표시] / 카메라 선택 / [검색]
- 다이얼이 R 일 때 후방 센서 칸에 영상 + 주차 보조선 + 후방 거리(cm)가 나온다.
  색: 60cm 밖 초록, 60~20cm 노랑, 20cm 이하 빨강 + 테두리 (아두이노 감속/정지 거리와 같음)
- R 이 아니면 원래 후방 센서 표시가 보인다. [항상 표시]를 켜면 다른 모드에서도 영상만 계속 보인다.
- 영상은 후방 카메라처럼 좌우 반전된다. 바꾸려면 camera_patch.py 의 CAMERA_MIRROR 를 False 로 하고 다시 만든다.
- 폰 카메라 등 주소를 쓰려면 카메라 칸에 주소를 직접 입력하고 Enter.

[알아둘 점]
- opencv 가 없으면 카메라만 꺼지고 나머지 계기판은 그대로 동작한다.
- 이 환경에서는 창(tkinter)과 실제 웹캠, Windows 소리, 실제 휠로는 시험하지 못했다.

[엔진 RPM 칸]
- 왼쪽 아래 '가속 페달 %' 칸을 '엔진 RPM (가상)' 칸으로 바꿨다. 아두이노가 보내는 가상 RPM(0~100%)을 0~8000 rpm으로 환산해서 표시한다.
- 최대값은 make_dashboard_cam.py 의 RPM_MAX_DISPLAY (기본 8000) 를 바꾸고 python make_dashboard_cam.py 로 다시 만들면 된다.
- 실제 RPM 센서는 없다. P 모드에서는 엑셀 값만큼, D/R 모드에서는 속도(출력 각도) 기준으로 올라간다. 아두이노 응답이 없으면 '—'로 표시.

[엔진 RPM 소리]
- 계기판의 원래 엔진음(PlaySound)은 끄고, 처음에 만들었던 부드러운 실시간 엔진음(numpy + sounddevice)을 쓴다.
- 이 소리는 따로 재생되어서 방향지시등/비상등/경적과 동시에 나도 끊기지 않는다. 위쪽 줄의 [엔진음] 체크로 켜고 끈다.
- P 모드에서 엑셀을 밟으면 RPM과 소리가 올라간다 (아두이노 응답이 있고 시동이 걸린 상태에서만).
- 엔진음은 4기통 엔진처럼 점화 주파수의 배음 + 배기 공명 + 흡기 바람 + 관성(올라갈 땐 빠르게, 내려갈 땐 천천히)으로 합성한다.
- 조정: engine_patch.py 의 ENGINE_CYLINDERS(기통 수), ENGINE_IDLE_RPM/ENGINE_MAX_RPM(회전수 범위), ENGINE_VOLUME(크기), ENGINE_IDLE_VOLUME(공회전 소리, 0이면 RPM 0에서 무음), ENGINE_NOISE(바람 소리)를 바꾸고 python make_dashboard_cam.py 로 다시 만든다.
- 경적, 후진 경고음, 방향지시등 소리는 계기판의 원래 소리 그대로다.

[자동 변속 (아두이노 VehicleDashboard_Arduino.ino 도 같이 업로드해야 함)]
- 버튼 9: D 모드에서 자동 변속 켜기 / 버튼 10: 수동으로 돌아가기. 기본은 수동이고, P/R로 갔다 오면 다시 수동으로 돌아간다.
- 자동 중에는 버튼 1/2 (수동 변속)을 무시한다.
- 올림: 엑셀을 약 84% 이상 밟고 속도가 현재 기어 최대의 90%에 닿을 때. 내림: 속도가 아래 기어 최대의 70% 아래로 떨어질 때. 최소 0.7초 간격.
  (아두이노 코드 위쪽 AUTO_UP_RATIO, AUTO_UP_ACCEL, AUTO_DOWN_RATIO, AUTO_SHIFT_MIN_MS 로 조정)
- 계기판: 자동일 때 1단/2단/3단 자리에 'AUTO · 현재 N단'이 표시된다. LCD 첫 줄에는 'D AG1' 처럼 표시.
- 아두이노가 기어 바이트의 0x40 비트로 자동 여부를 알려 준다 (이전 코드와 섞어 쓰면 AUTO 표시만 안 나옴).

[수동 변속 제한 + 변속 순간 속도 감소 (아두이노)]
- 올리기: 현재 기어 최대 속도의 60% 이상일 때만 가능 (정지 상태에서는 올라가지 않음). SHIFT_UP_MIN_RATIO
- 내리기: 속도가 내리려는 기어의 최대 속도보다 높으면 막힘. SHIFT_DOWN_MARGIN
- 막히면 LCD 둘째 줄에 NO SHIFT 가 1.2초 표시된다.
- 변속하면 0.45초 동안 동력이 끊겨 속도가 변속 순간의 75%까지 줄었다가 새 기어로 다시 가속한다 (자동 변속에도 적용). SHIFT_DIP_MS, SHIFT_DIP_KEEP
- RPM 소리는 기어 최대 속도 대비 현재 속도로 정해져서, 올리면 RPM이 떨어지고 내리면 올라간다.
- tests/test_shift.cpp 를 쓰면 이 동작을 PC에서 확인할 수 있다:  g++ -std=c++17 -Itests tests/test_shift.cpp -o test_shift && ./test_shift
  (원래 tests/test_firmware.cpp 는 정지 상태에서 기어가 올라가는 것을 기대해서 이 규칙과 맞지 않아 실패한다.)
