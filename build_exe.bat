@echo off
REM ============================================================
REM  Build AI Video Blender into a single Windows .exe
REM ============================================================

echo Step 1/3: Ensuring the AI model is downloaded...
python -c "import video_engine; print(video_engine.get_model_path(log=print))"
if errorlevel 1 goto :error

echo.
echo Step 2/3: Installing build dependencies...
python -m pip install -r requirements.txt
if errorlevel 1 goto :error

echo.
echo Step 3/3: Building the EXE with PyInstaller...
python -m PyInstaller --noconfirm --onefile --windowed ^
  --name "AIVideoBlender" ^
  --icon "app.ico" ^
  --version-file "version_info.txt" ^
  --add-data "starry_night.t7;." ^
  --add-data "app.ico;." ^
  --collect-submodules yt_dlp ^
  --collect-all imageio_ffmpeg ^
  app.py
if errorlevel 1 goto :error

echo.
echo ============================================================
echo  SUCCESS! Your EXE is here: dist\AIVideoBlender.exe
echo ============================================================
goto :eof

:error
echo.
echo Build failed. Please read the error message above.
exit /b 1
