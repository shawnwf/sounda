# 项目结构验证脚本 (Windows PowerShell)

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$ErrorCount = 0
$WarningCount = 0

Write-Host "============================================================================" -ForegroundColor Cyan
Write-Host "📋 RoboMaster S1 项目结构验证"  -ForegroundColor Cyan
Write-Host "============================================================================" -ForegroundColor Cyan
Write-Host "项目路径: $ProjectRoot"
Write-Host ""

# 检查文件
function Check-Item {
    param(
        [string]$Path,
        [bool]$IsDirectory = $false
    )
    
    if (Test-Path -Path $Path) {
        $displayPath = if ($IsDirectory) { "$Path\" } else { $Path }
        Write-Host "✅ $displayPath" -ForegroundColor Green
        return $true
    } else {
        $displayPath = if ($IsDirectory) { "$Path\" } else { $Path }
        Write-Host "❌ $displayPath" -ForegroundColor Red
        $script:ErrorCount++
        return $false
    }
}

Write-Host "📂 核心项目文件" -ForegroundColor Yellow
Check-Item "$ProjectRoot\s1_vlm_robot" $true
Check-Item "$ProjectRoot\robomaster_sdk_can" $true
Check-Item "$ProjectRoot\models" $true

Write-Host ""
Write-Host "📦 s1_vlm_robot 项目文件" -ForegroundColor Yellow
Check-Item "$ProjectRoot\s1_vlm_robot\setup.py"
Check-Item "$ProjectRoot\s1_vlm_robot\package.xml"
Check-Item "$ProjectRoot\s1_vlm_robot\CMakeLists.txt"

Write-Host ""
Write-Host "🐍 Python 节点文件" -ForegroundColor Yellow
Check-Item "$ProjectRoot\s1_vlm_robot\s1_vlm_robot\nodes\audio_node.py"
Check-Item "$ProjectRoot\s1_vlm_robot\s1_vlm_robot\nodes\vlm_parser_node.py"
Check-Item "$ProjectRoot\s1_vlm_robot\s1_vlm_robot\nodes\s1_control_node.py"
Check-Item "$ProjectRoot\s1_vlm_robot\s1_vlm_robot\__init__.py"
Check-Item "$ProjectRoot\s1_vlm_robot\s1_vlm_robot\nodes\__init__.py"

Write-Host ""
Write-Host "🚀 启动和配置文件" -ForegroundColor Yellow
Check-Item "$ProjectRoot\s1_vlm_robot\launch\s1_vlm_robot.launch.py"
Check-Item "$ProjectRoot\s1_vlm_robot\config\vlm_prompt.yaml"

Write-Host ""
Write-Host "📥 模型下载脚本" -ForegroundColor Yellow
Check-Item "$ProjectRoot\s1_vlm_robot\scripts\download_audio_models.py"
Check-Item "$ProjectRoot\s1_vlm_robot\scripts\download_vila_models.py"

Write-Host ""
Write-Host "🔧 编译和部署" -ForegroundColor Yellow
Check-Item "$ProjectRoot\robomaster_sdk_can\build.sh"
Check-Item "$ProjectRoot\robomaster_sdk_can\build.bat"
Check-Item "$ProjectRoot\BUILD_AND_DEPLOY_GUIDE.md"
Check-Item "$ProjectRoot\QUICK_START.md"

Write-Host ""
Write-Host "📂 RoboMaster SDK 文件" -ForegroundColor Yellow
Check-Item "$ProjectRoot\robomaster_sdk_can\src" $true
Check-Item "$ProjectRoot\robomaster_sdk_can\include" $true
Check-Item "$ProjectRoot\robomaster_sdk_can\examples" $true
Check-Item "$ProjectRoot\robomaster_sdk_can\CMakeLists.txt"
Check-Item "$ProjectRoot\robomaster_sdk_can\examples\s1_move.cpp"
Check-Item "$ProjectRoot\robomaster_sdk_can\examples\run_vel.cpp"

Write-Host ""
Write-Host "⚙️ 黑盒驱动存放位置" -ForegroundColor Yellow
Check-Item "$ProjectRoot\s1_vlm_robot\blackbox" $true
Write-Host "   (编译后的黑盒驱动将存放在此处)" -ForegroundColor Gray

Write-Host ""
Write-Host "============================================================================" -ForegroundColor Cyan

if ($ErrorCount -eq 0) {
    Write-Host "✅ 项目结构基本完整！" -ForegroundColor Green
} else {
    Write-Host "⚠️ 发现 $ErrorCount 个缺失文件，请查看上面的详细信息" -ForegroundColor Yellow
}

Write-Host "============================================================================" -ForegroundColor Cyan

Write-Host ""
Write-Host "📊 项目统计:" -ForegroundColor Yellow
$pythonFiles = (Get-ChildItem -Path "$ProjectRoot\s1_vlm_robot" -Filter "*.py" -Recurse | Measure-Object).Count
$cppFiles = (Get-ChildItem -Path "$ProjectRoot\robomaster_sdk_can" -Filter "*.cpp" -Recurse | Measure-Object).Count
$hppFiles = (Get-ChildItem -Path "$ProjectRoot\robomaster_sdk_can" -Filter "*.hpp" -Recurse | Measure-Object).Count
$docsFiles = (Get-ChildItem -Path "$ProjectRoot" -MaxDepth 1 -Filter "*.md" | Measure-Object).Count

Write-Host "  Python 文件数: $pythonFiles"
Write-Host "  C++ 文件数: $($cppFiles + $hppFiles)"
Write-Host "  文档文件数: $docsFiles"

Write-Host ""
Write-Host "🎯 后续步骤:" -ForegroundColor Yellow
Write-Host ""
Write-Host "1️⃣  编译 RoboMaster 驱动 (选择一个):" -ForegroundColor Cyan
Write-Host ""
Write-Host "    Windows (需要 CMake):"
Write-Host "    cd '$ProjectRoot\robomaster_sdk_can' && .\build.bat"
Write-Host ""
Write-Host "    Linux/Jetson:"
Write-Host "    cd '$ProjectRoot/robomaster_sdk_can' && bash build.sh"
Write-Host ""
Write-Host "2️⃣ 下载所有 AI 模型 (Linux/Jetson):" -ForegroundColor Cyan
Write-Host ""
Write-Host "    bash '$ProjectRoot/download_all_models.sh'"
Write-Host ""
Write-Host "3️⃣  在 Jetson 上启动系统:" -ForegroundColor Cyan
Write-Host ""
Write-Host "    ros2 launch s1_vlm_robot s1_vlm_robot.launch.py"
Write-Host ""
Write-Host "============================================================================" -ForegroundColor Cyan
Write-Host "📖 详细文档:" -ForegroundColor Yellow
Write-Host "   - BUILD_AND_DEPLOY_GUIDE.md (完整部署指南)"
Write-Host "   - QUICK_START.md (快速开始)"
Write-Host "   - 声波.md (架构设计文档)"
Write-Host "============================================================================" -ForegroundColor Cyan
