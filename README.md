# 车辆信息查询系统

基于 Python + Gradio 的车辆信息查询Web应用，使用ModelArts Studio API实现AI智能解析功能。

## 功能特点

1. **美观的Web界面** - 使用Gradio 4.44.1构建现代化UI，左右分栏布局
2. **智能输入识别** - 支持输入车辆型号或VIN码（车架号），自动识别并解析
3. **AI智能解析** - 调用ModelArts Studio大模型API获取详细车辆信息
4. **页签式展示** - VIN解析信息和车辆核心信息分页签显示，清晰易读
5. **环境变量配置** - API配置通过环境变量管理，安全便捷
6. **自动重试机制** - 网络异常自动重试，提高成功率
7. **Markdown清理** - 自动去除API返回中的markdown语法，显示纯净内容

## 项目结构

```
car_information/
├── app.py              # 主应用代码
├── requirements.txt    # Python依赖
├── run.sh             # Linux/Mac启动脚本
├── run.bat            # Windows启动脚本
└── README.md          # 说明文档
```

## 技术栈

- **Python 3.x** - 编程语言
- **Gradio 4.44.1** - Web界面框架
- **OpenAI SDK** - API调用库（兼容ModelArts Studio）
- **httpx** - HTTP客户端（超时控制）

## 环境变量说明

应用需要以下环境变量：

| 变量名 | 说明 | 示例值 |
|--------|------|--------|
| `API_URL` | API基础地址 | `https://api.modelarts-maas.com/openai/v1` |
| `MODEL_NAME` | 模型名称 | `glm-5` |
| `API_KEY` | API密钥 | 从ModelArts Studio获取 |

## 快速启动

### Windows系统

双击运行 `run.bat` 或在命令行执行：
```cmd
run.bat
```

### Linux/Mac系统

```bash
chmod +x run.sh
./run.sh
```

### 手动启动

1. 安装依赖：
```bash
pip install -r requirements.txt
```

2. 设置环境变量：
```bash
# Linux/Mac
export API_URL="https://api.modelarts-maas.com/openai/v1"
export MODEL_NAME="glm-5"
export API_KEY="your_api_key_here"

# Windows CMD
set API_URL=https://api.modelarts-maas.com/openai/v1
set MODEL_NAME=glm-5
set API_KEY=your_api_key_here

# Windows PowerShell
$env:API_URL="https://api.modelarts-maas.com/openai/v1"
$env:MODEL_NAME="glm-5"
$env:API_KEY="your_api_key_here"
```

3. 启动应用：
```bash
python app.py
```

## 使用说明

1. 启动应用后，浏览器访问 `http://localhost:7860`
2. 在左侧输入框中输入车辆型号（如"三菱帕杰罗 2018款"）或VIN码
3. 点击"🔍 查询车辆信息"按钮或按回车键
4. 在右侧查看解析结果：
   - **车辆型号解析**页签：显示VIN码或车辆型号的详细解析
   - **车辆核心信息**页签：显示车辆的核心参数信息

## 界面布局

### 左侧面板 - 输入查询
- 输入框：支持输入车辆型号或VIN码
- 查询按钮：点击或回车触发查询
- 使用说明：操作指引

### 右侧面板 - 查询结果
- **车辆型号解析**页签：
  - 大文本框显示完整的解析内容
  - 自动去除markdown语法
  - 只显示VIN解析部分，不包含标题
  
- **车辆核心信息**页签：
  - 8个独立文本框分字段显示
  - 品牌/车型、底盘代号、发动机
  - 变速箱、驱动形式、车身
  - 产地、年款

## VIN码解析示例

### 标准VIN码（17位）
输入：`JEMR63R48J0000001`

解析结果：
- 第1位：生产国（J - 日本）
- 第2-3位：制造商（E4 - 三菱汽车）
- 第4位：车型大类（M - SUV/越野车）
- 第5位：车身/平台（R - 帕杰罗V7系列）
- 第6位：发动机（6 - 3.0L V6）
- 第7位：变速箱/配置（3 - 自动变速箱）
- 第8位：Restraint/市场（R - 右舵、日本/亚太版）
- 第9位：车身形式（4 - 5门、长轴）
- 第10位：校验位（8）
- 第11位：生产年份（J - 2018款）

### 非标准车辆型号代码
输入：`CSA7182AC`

解析结果：
- CSA：企业代码（重庆长安汽车）
- 7：车辆类型（轿车）
- 18：发动机排量（1.8升）
- 2：产品序列号
- AC：配置/版本代码

## 车辆核心信息

系统会提取并展示以下核心参数：
- **品牌/车型**：车辆品牌和具体车型
- **底盘代号**：底盘平台代号
- **发动机**：发动机型号和参数
- **变速箱**：变速箱类型
- **驱动形式**：驱动方式（如四驱、前驱等）
- **车身**：车身结构和座位数
- **产地**：生产地
- **年款**：生产年份

## 技术特性

### API调用
- 使用OpenAI SDK兼容模式调用ModelArts Studio API
- 总超时时间：300秒
- 连接超时：60秒
- 自动重试：最多3次，间隔5秒

### 内容处理
- 自动清理markdown语法（`**`、`__`、`*`、`_`、`` ` ``）
- 提取VIN解析部分，去除标题
- 智能匹配核心信息字段

### 错误处理
- 网络超时自动重试
- 连接错误友好提示
- API错误详细显示

## 注意事项

- 确保网络可访问API地址
- API密钥请妥善保管，不要提交到代码仓库
- 如需更换API，只需修改环境变量即可
- 首次使用需要安装依赖：`pip install -r requirements.txt`
- 建议使用Python 3.8及以上版本

## 依赖版本

```
gradio==4.44.1
requests>=2.28.0
openai>=1.0.0
```

## 更新日志

### v1.0.0
- 初始版本发布
- 支持VIN码和车辆型号解析
- 实现左右分栏布局
- 添加页签式信息展示
- 集成ModelArts Studio API
- 实现自动重试和错误处理
- 优化markdown语法清理
