@echo off
setlocal
cd /d "%~dp0" || exit /b 1
g++ -std=c++11 -Os -Wall -Wextra -Wno-missing-field-initializers -mwindows -static -s desktop.cpp -o Rendr.exe -lcomdlg32 -lgdi32 -lshell32
if errorlevel 1 exit /b 1
echo Built "%CD%\Rendr.exe"
