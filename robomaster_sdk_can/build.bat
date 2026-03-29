@echo off
REM RoboMaster SDK CAN 编译脚本 - Windows 平台
REM 需要: CMake, MinGW 或 Visual Studio, Git

setlocal enabledelayedexpansion

set PROJECT_ROOT=%~dp0..
set BUILD_DIR=%PROJECT_ROOT%\build
set OUTPUT_DIR=%PROJECT_ROOT%\s1_vlm_robot\blackbox

echo ============================================================================
echo 🔧 RoboMaster CAN SDK 编译脚本 (Windows)
echo ============================================================================
echo 📂 项目路径: %PROJECT_ROOT%
echo 📂 输出路径: %OUTPUT_DIR%

REM 检查 CMake
where cmake >nul 2>nul
if %ERRORLEVEL% NEQ 0 (
    echo ❌ 错误: 未找到 CMake
    echo    请安装 CMake: https://cmake.org/download/
    exit /b 1
)

REM 创建编译目录
if not exist "%BUILD_DIR%" mkdir "%BUILD_DIR%"
cd /d "%BUILD_DIR%"

REM CMake 配置
echo.
echo 🔨 执行 CMake 配置...
cmake -DCMAKE_BUILD_TYPE=Release ..
if %ERRORLEVEL% NEQ 0 (
    echo ❌ CMake 配置失败
    exit /b 1
)

REM 编译
echo.
echo ⚙️  编译项目...
cmake --build . --config Release -j %NUMBER_OF_PROCESSORS%
if %ERRORLEVEL% NEQ 0 (
    echo ❌ 编译失败
    exit /b 1
)

REM 创建输出目录
if not exist "%OUTPUT_DIR%" mkdir "%OUTPUT_DIR%"

REM 复制黑盒二进制文件
echo.
echo 📦 复制编译产物...
copy examples\Release\s1_move.exe "%OUTPUT_DIR%\s1_move.exe" >nul 2>&1 || copy examples\s1_move.exe "%OUTPUT_DIR%\s1_move.exe" >nul 2>&1
if exist "%OUTPUT_DIR%\s1_move.exe" (
    echo ✅ s1_move.exe 已复制
) else (
    echo ⚠️  警告: 未能找到 s1_move.exe，请手动复制
)

REM 复制其他示例程序
copy examples\Release\run_vel.exe "%OUTPUT_DIR%\run_vel.exe" >nul 2>&1
copy examples\Release\read_enc.exe "%OUTPUT_DIR%\read_enc.exe" >nul 2>&1
copy examples\Release\move_gimbal.exe "%OUTPUT_DIR%\move_gimbal.exe" >nul 2>&1

echo.
echo ============================================================================
echo ✅ 编译完成！
echo ============================================================================
echo 📂 黑盒驱动已放入: %OUTPUT_DIR%\
echo    - s1_move.exe (主控制程序)
echo    - 其他示例程序
echo.
echo 💡 注意: 这些程序需要在 Linux/Jetson 环境中运行
echo    建议用 WSL 或在目标 Jetson 设备上编译运行
echo ============================================================================

endlocal
