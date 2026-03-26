#!/bin/bash

# 设置环境变量
export API_URL="https://api.modelarts-maas.com/openai/v1"
export MODEL_NAME="glm-5"
export API_KEY="your_api_key"

# 显示配置信息（隐藏API KEY的完整内容）
echo "======================================"
echo "车辆信息查询系统启动中..."
echo "======================================"
echo "API地址: $API_URL"
echo "模型名称: $MODEL_NAME"
echo "API密钥: ${API_KEY:0:10}...${API_KEY: -10}"
echo "======================================"

# 检查Python是否安装
if ! command -v python &> /dev/null; then
    echo "错误: 未找到Python，请先安装Python"
    exit 1
fi

# 检查依赖是否安装，如果没有则安装
echo "检查依赖..."
pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt -q

# 启动应用
echo "启动应用..."
python app.py
