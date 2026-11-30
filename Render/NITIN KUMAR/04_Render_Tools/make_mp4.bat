@echo off
setlocal EnableExtensions
REM ======================================================================
REM  F21GA Part 2 - turn Movie Render Queue JPEG frames into an MP4
REM  Double-click  = final render (08_Renders\LS_Engine_V2_Final -> Video.mp4)
REM  Or drag any frames folder onto this file.
REM  H.264, 30 fps, yuv420p (plays everywhere), capped at ~3 Mbit/s so a
REM  55 s video stays around 20 MB (brief: files under 25 MB).
REM ======================================================================
set "KIT=%~dp0.."
set "SRC=%~1"
if "%SRC%"=="" set "SRC=%KIT%\08_Renders\LS_Engine_V2_Final"

where ffmpeg >nul 2>nul
if errorlevel 1 (
  echo.
  echo  ffmpeg was not found on this PC.
  echo  Install it once: open PowerShell and run   winget install Gyan.FFmpeg
  echo  then CLOSE this window and double-click make_mp4.bat again.
  echo.
  pause
  exit /b 1
)

set "EXT="
if exist "%SRC%\frame.0000.jpeg" set "EXT=jpeg"
if exist "%SRC%\frame.0000.jpg"  set "EXT=jpg"
if exist "%SRC%\frame.0000.png"  set "EXT=png"
if "%EXT%"=="" (
  echo No frames found in "%SRC%"  ^(expected frame.0000.jpeg^)
  pause
  exit /b 1
)

for %%I in ("%SRC%") do set "NAME=%%~nxI"
set "OUT=%KIT%\08_Renders\%NAME%.mp4"
if /I "%NAME%"=="LS_Engine_V2_Final" set "OUT=%KIT%\08_Renders\Video.mp4"

ffmpeg -y -hide_banner -loglevel warning -stats -framerate 30 -start_number 0 -i "%SRC%\frame.%%04d.%EXT%" ^
  -c:v libx264 -preset slow -crf 21 -maxrate 3000k -bufsize 6000k -pix_fmt yuv420p -movflags +faststart "%OUT%"

echo.
echo  Done: "%OUT%"
for %%A in ("%OUT%") do echo  Size: %%~zA bytes   ^(must be under 26214400 = 25 MB^)
echo.
pause
