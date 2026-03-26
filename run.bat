@echo off
chcp 65001 >nul

REM 设置环境变量
set API_URL=https://api.modelarts-maas.com/openai/v1
set MODEL_NAME=glm-5
set API_KEY=your_api_key

REM 显示配置信息
echo ======================================
echo 车辆信息查询系统启动中...
echo ======================================
echo API地址: %API_URL%
echo 模型名称: %MODEL_NAME%
echo API密钥: %API_KEY:~0,10%...%API_KEY:~-10%
echo ======================================

REM 检查Python是否安装
python --version >nul 2>&1
if errorlevel 1 (
    echo 错误: 未找到Python，请先安装Python
    pause
    exit /b 1
)

REM 检查依赖是否安装
echo 检查依赖...
pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt -q

REM 启动应用
echo 启动应用...
python app.py

pause
