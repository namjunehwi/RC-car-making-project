@echo off
cd /d "%~dp0"
echo Building VehicleDashboard_Cam.exe - close any running app first
py -m pip install pyinstaller pyserial numpy opencv-python sounddevice
py -m PyInstaller --noconfirm --onefile --windowed --collect-all sounddevice --name VehicleDashboard_Cam --distpath . --workpath build_cam --specpath build_cam VehicleDashboard_cam.py
pause
