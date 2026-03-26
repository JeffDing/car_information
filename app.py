import os
import gradio as gr
from openai import OpenAI
import httpx
import time
import re

# 从环境变量获取配置
API_URL = os.environ.get("API_URL", "")
MODEL_NAME = os.environ.get("MODEL_NAME", "")
API_KEY = os.environ.get("API_KEY", "")

# VIN码正则表达式：11位字母和数字（不含I、O、Q）
VIN_PATTERN = re.compile(r'^[A-HJ-NPR-Z0-9]{11}

# 初始化OpenAI客户端，配置更长的超时时间
if API_URL and API_KEY:
    client = OpenAI(
        api_key=API_KEY,
        base_url=API_URL,
        timeout=httpx.Timeout(300.0, connect=60.0),  # 总超时300秒，连接超时60秒
        max_retries=2  # OpenAI库内置重试
    )
else:
    client = None

def validate_vin(vin):
    """
    验证VIN码格式
    返回: (is_valid, error_message)
    """
    if not vin or not vin.strip():
        return False, "请输入VIN码"
    
    vin = vin.strip().upper()
    
    # 检查长度
    if len(vin) != 11:
        return False, f"VIN码必须是11位，当前输入了{len(vin)}位"
    
    # 检查字符格式
    if not VIN_PATTERN.match(vin):
        # 检查是否包含非法字符
        invalid_chars = set(re.findall(r'[^A-HJ-NPR-Z0-9]', vin))
        if invalid_chars:
            return False, f"VIN码包含非法字符: {', '.join(invalid_chars)}。VIN码只能包含数字和字母（不含I、O、Q）"
        return False, "VIN码格式不正确，请检查输入"
    
    return True, ""

def query_vehicle_info(user_input):
    """
    调用大模型API查询车辆信息
    返回: (vin_text, core_info) - vin_text是清理后的原始文本，core_info是解析后的字典
    """
    if not user_input or user_input.strip() == "":
        return "请输入VIN码", {}
    
    # 验证VIN码格式
    is_valid, error_msg = validate_vin(user_input)
    if not is_valid:
        return f"❌ 输入错误: {error_msg}", {}
    
    if not API_URL or not MODEL_NAME or not API_KEY or not client:
        return "环境变量未正确设置，请检查API_URL、MODEL_NAME和API_KEY", {}
    
    # 构建提示词
    prompt = f"""请分析以下VIN码（车架号），并提供详细的解析结果。

用户输入：{user_input}

请按照以下格式返回结果：

## VIN解析
请逐段解析VIN码的每一位含义，格式如：
- 第X位 [字符]：含义说明——详细描述。

## 车辆核心信息
请提供以下信息：
- 品牌/车型：
- 底盘代号：
- 发动机：
- 变速箱：
- 驱动形式：
- 车身：
- 产地：
- 年款：

请确保信息准确、详细。"""
    
    # 重试机制
    max_retries = 3
    retry_delay = 5  # 重试间隔秒数
    
    for attempt in range(max_retries):
        try:
            # 使用OpenAI库调用API
            response = client.chat.completions.create(
                model=MODEL_NAME,
                messages=[
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=2000
            )
            
            # 获取响应内容
            content = response.choices[0].message.content
            
            # 清理markdown语法
            content = content.replace('**', '')  # 移除粗体标记
            content = content.replace('__', '')  # 移除另一种粗体标记
            content = content.replace('*', '')   # 移除斜体标记
            content = content.replace('_', '')   # 移除另一种斜体标记
            content = content.replace('`', '')   # 移除代码标记
            
            # 提取VIN解析部分内容
            vin_text = extract_vin_section(content)
            
            # 解析核心信息
            core_info = parse_core_info(content)
            
            return vin_text, core_info
            
        except Exception as e:
            error_msg = str(e)
            # 判断是否为超时或连接错误
            if "timeout" in error_msg.lower() or "timed out" in error_msg.lower() or "connection" in error_msg.lower():
                if attempt < max_retries - 1:
                    # 还有重试机会
                    time.sleep(retry_delay)
                    continue
                else:
                    return f"API连接失败，已重试{max_retries}次。错误信息: {error_msg}", {}
            else:
                if attempt < max_retries - 1:
                    # 还有重试机会
                    time.sleep(retry_delay)
                    continue
                else:
                    return f"API调用失败: {error_msg}", {}
    
    return "未知错误", {}

def extract_vin_section(content):
    """
    提取VIN解析部分的内容，去除标题
    支持VIN码解析和车型名称解析两种情况
    """
    lines = content.split('\n')
    vin_section = []
    in_vin_section = False
    found_vin_title = False
    
    for line in lines:
        stripped_line = line.strip()
        
        # 检测VIN解析标题（多种格式）
        if 'VIN解析' in stripped_line or 'VIN 逐段解析' in stripped_line:
            in_vin_section = True
            found_vin_title = True
            continue  # 跳过标题行
        
        # 检测核心信息标题，结束VIN部分
        if '核心信息' in stripped_line or ('车辆' in stripped_line and '信息' in stripped_line and '核心' in stripped_line):
            in_vin_section = False
            continue
        
        # 如果在VIN部分，收集内容
        if in_vin_section:
            # 跳过空行和markdown标题
            if stripped_line and not stripped_line.startswith('#'):
                vin_section.append(stripped_line)
    
    # 如果找到了VIN部分且有内容，返回提取的内容
    if found_vin_title and vin_section:
        return '\n'.join(vin_section)
    
    # 如果没有找到VIN标题，说明可能是车型名称输入
    # 提取核心信息之前的所有内容作为解析结果
    if not found_vin_title:
        all_content = []
        for line in lines:
            stripped_line = line.strip()
            # 遇到核心信息标题就停止
            if '核心信息' in stripped_line or ('车辆' in stripped_line and '信息' in stripped_line and '核心' in stripped_line):
                break
            # 跳过空行和markdown标题
            if stripped_line and not stripped_line.startswith('#'):
                all_content.append(stripped_line)
        
        if all_content:
            return '\n'.join(all_content)
    
    # 如果都没有，返回原始内容
    return content

def parse_vin_details(vin_text):
    """
    解析VIN码详细信息，提取标签和值
    格式：- 第X位 [字符]：含义说明——详细描述
    返回: (details_dict, summary_text)
    """
    import re
    details = {}
    summary_lines = []
    
    lines = vin_text.split('\n')
    
    for line in lines:
        line = line.strip()
        if not line or not line.startswith('-'):
            continue
        
        # 移除开头的 '- '
        content = line[1:].strip()
        
        # 查找第一个冒号的位置
        colon_pos = content.find('：')
        if colon_pos == -1:
            colon_pos = content.find(':')
        
        if colon_pos == -1:
            continue
        
        # 提取位置信息作为key（第X位 或 第X-Y位）
        # 使用正则表达式匹配 "第X位" 或 "第X-Y位"
        pos_match = re.match(r'(第\d+(-\d+)?位)', content[:colon_pos])
        if pos_match:
            key = pos_match.group(1)
        else:
            # 如果正则匹配失败，使用整个前缀
            key = content[:colon_pos].strip()
        
        # 提取标签（第一个冒号后面的内容）
        label_part = content[colon_pos + 1:].strip()
        
        # 查找破折号的位置（——）
        dash_pos = label_part.find('——')
        if dash_pos == -1:
            # 如果没有破折号，整个作为值
            label = label_part
            value = ""
        else:
            # 分割标签和值
            label = label_part[:dash_pos].strip()
            value = label_part[dash_pos + 2:].strip()  # +2 因为——是两个字符
        
        details[key] = {'label': label, 'value': value}
        summary_lines.append(line)
    
    summary_text = '\n'.join(summary_lines)
    return details, summary_text

def parse_core_info(content):
    """
    只解析车辆核心信息
    """
    core_info = {}
    
    lines = content.split('\n')
    current_section = None
    
    for i, line in enumerate(lines):
        line = line.strip()
        
        # 判断当前区域
        if '核心信息' in line or ('车辆' in line and '信息' in line):
            current_section = 'core'
            continue
        
        # 跳过空行和标题行
        if not line or line.startswith('#'):
            continue
        
        # 解析核心信息
        if current_section == 'core':
            # 支持格式：
            # 1. - 字段：值
            # 2. 字段：值
            if line.startswith('-'):
                content_part = line[1:].strip()
            else:
                content_part = line
            
            # 尝试多种分隔符
            if '：' in content_part:
                parts = content_part.split('：', 1)
            elif ':' in content_part:
                parts = content_part.split(':', 1)
            else:
                parts = None
            
            if parts and len(parts) == 2:
                key = parts[0].strip()
                value = parts[1].strip()
                # 标准化key的名称
                key_mapping = {
                    '品牌/车型': '品牌/车型',
                    '品牌': '品牌/车型',
                    '车型': '品牌/车型',
                    '底盘代号': '底盘代号',
                    '底盘': '底盘代号',
                    '发动机': '发动机',
                    '变速箱': '变速箱',
                    '驱动形式': '驱动形式',
                    '驱动': '驱动形式',
                    '车身': '车身',
                    '产地': '产地',
                    '年款': '年款',
                    '年份': '年款'
                }
                standard_key = key_mapping.get(key, key)
                core_info[standard_key] = value
    
    return core_info

def create_interface():
    """
    创建Gradio界面
    """
    # 自定义CSS样式
    custom_css = """
    .gradio-container {
        font-family: 'Microsoft YaHei', 'SimHei', Arial, sans-serif !important;
    }
    .main-title {
        text-align: center;
        color: #2c3e50;
        font-size: 28px;
        font-weight: bold;
        margin-bottom: 10px;
    }
    .section-title {
        color: #34495e;
        font-size: 20px;
        font-weight: bold;
        margin-top: 20px;
        margin-bottom: 10px;
        border-bottom: 2px solid #3498db;
        padding-bottom: 5px;
    }
    .input-box {
        border: 2px solid #3498db !important;
        border-radius: 8px !important;
    }
    .info-box {
        background-color: #f8f9fa !important;
        border: 1px solid #dee2e6 !important;
        border-radius: 6px !important;
    }
    .left-panel {
        background-color: #ffffff;
        padding: 20px;
        border-radius: 10px;
        box-shadow: 0 2px 10px rgba(0,0,0,0.1);
    }
    .right-panel {
        background-color: #ffffff;
        padding: 20px;
        border-radius: 10px;
        box-shadow: 0 2px 10px rgba(0,0,0,0.1);
    }
    """
    
    with gr.Blocks(css=custom_css, title="车辆信息查询系统") as demo:
        # 标题
        gr.HTML("""
            <div class="main-title">
                🚗 车辆信息查询系统
            </div>
            <p style="text-align: center; color: #7f8c8d; font-size: 14px;">
                输入车架号(VIN码)，获取详细车辆信息
            </p>
        """)
        
        # 左右布局
        with gr.Row():
            # 左侧：输入区域
            with gr.Column(scale=1, elem_classes=["left-panel"]):
                gr.HTML('<div class="section-title">📝 输入查询</div>')
                
                user_input = gr.Textbox(
                    label="请输入车架号(VIN码前11位)",
                    placeholder="例如：LSGGF52X3AF",
                    lines=3,
                    elem_classes=["input-box"]
                )
                
                query_btn = gr.Button(
                    "🔍 查询车辆信息",
                    variant="primary",
                    size="lg"
                )
                
                # 添加使用说明
                gr.HTML("""
                    <div style="margin-top: 20px; padding: 15px; background-color: #e8f4f8; border-radius: 8px;">
                        <h4 style="color: #2980b9; margin-bottom: 10px;">💡 使用说明</h4>
                        <ul style="color: #34495e; font-size: 13px; line-height: 1.8;">
                            <li>请输入VIN码（车架号）的前11位</li>
                            <li>VIN码只能包含数字和字母（不含I、O、Q）</li>
                            <li>VIN码可在车辆行驶证上找到</li>
                            <li>点击查询按钮或按回车键查询</li>
                        </ul>
                    </div>
                """)
            
            # 右侧：结果显示区域
            with gr.Column(scale=2, elem_classes=["right-panel"]):
                gr.HTML('<div class="section-title">📊 查询结果</div>')
                
                # 使用页签显示车辆信息解析结果
                with gr.Tabs() as tabs:
                    # 车辆型号解析页签 - 只保留一个文本框
                    with gr.TabItem("📋 车辆型号解析"):
                        vin_summary = gr.Textbox(
                            label="",
                            value="",
                            lines=15,
                            interactive=False,
                            elem_classes=["info-box"]
                        )
                    
                    # 车辆核心信息页签
                    with gr.TabItem("🚙 车辆核心信息"):
                        core_fields = {}
                        core_labels = [
                            "品牌/车型", "底盘代号", "发动机", 
                            "变速箱", "驱动形式", "车身",
                            "产地", "年款"
                        ]
                        
                        for label in core_labels:
                            core_fields[label] = gr.Textbox(
                                label=label,
                                value="",
                                interactive=False,
                                elem_classes=["info-box"]
                            )
        
        # 绑定查询事件
        def on_query(input_text):
            # 实际查询 - vin_text是清理后的原始文本
            vin_text, core_info = query_vehicle_info(input_text)
            
            # 检查是否是错误信息（core_info为空且vin_text包含错误提示）
            if not core_info and vin_text:
                # 直接显示错误信息
                return [vin_text] + [""] * len(core_labels)
            
            # 解析VIN详细信息，获取汇总文本
            vin_details, summary_text = parse_vin_details(vin_text)
            
            # 准备核心信息输出
            core_outputs = {}
            for label in core_labels:
                # 尝试直接匹配
                if label in core_info:
                    core_outputs[label] = core_info[label]
                else:
                    # 尝试模糊匹配
                    found = False
                    for key, value in core_info.items():
                        if label in key or key in label:
                            core_outputs[label] = value
                            found = True
                            break
                    if not found:
                        core_outputs[label] = ""
            
            return [summary_text] + list(core_outputs.values())
        
        # 设置输出组件列表
        output_components = [vin_summary] + list(core_fields.values())
        
        query_btn.click(
            fn=on_query,
            inputs=[user_input],
            outputs=output_components
        )
        
        # 回车键也可以触发查询
        user_input.submit(
            fn=on_query,
            inputs=[user_input],
            outputs=output_components
        )
    
    return demo

if __name__ == "__main__":
    # 检查环境变量
    if not API_URL or not MODEL_NAME or not API_KEY:
        print("警告：请确保设置了以下环境变量：")
        print("  - API_URL: API基础地址")
        print("  - MODEL_NAME: 模型名称")
        print("  - API_KEY: API密钥")
        print("\n可以通过 run.sh 或 run.bat 脚本设置环境变量并启动应用")
    
    demo = create_interface()
    demo.launch(
        server_name="0.0.0.0",
        server_port=7860,
        share=False,
        show_error=True,
        # 增加最大线程数
        max_threads=40
    )
)

# 初始化OpenAI客户端，配置更长的超时时间
if API_URL and API_KEY:
    client = OpenAI(
        api_key=API_KEY,
        base_url=API_URL,
        timeout=httpx.Timeout(300.0, connect=60.0),  # 总超时300秒，连接超时60秒
        max_retries=2  # OpenAI库内置重试
    )
else:
    client = None

def validate_vin(vin):
    """
    验证VIN码格式
    返回: (is_valid, error_message)
    """
    if not vin or not vin.strip():
        return False, "请输入VIN码"
    
    vin = vin.strip().upper()
    
    # 检查长度
    if len(vin) != 11:
        return False, f"VIN码必须是11位，当前输入了{len(vin)}位"
    
    # 检查字符格式
    if not VIN_PATTERN.match(vin):
        # 检查是否包含非法字符
        invalid_chars = set(re.findall(r'[^A-HJ-NPR-Z0-9]', vin))
        if invalid_chars:
            return False, f"VIN码包含非法字符: {', '.join(invalid_chars)}。VIN码只能包含数字和字母（不含I、O、Q）"
        return False, "VIN码格式不正确，请检查输入"
    
    return True, ""

def query_vehicle_info(user_input):
    """
    调用大模型API查询车辆信息
    返回: (vin_text, core_info) - vin_text是清理后的原始文本，core_info是解析后的字典
    """
    if not user_input or user_input.strip() == "":
        return "请输入VIN码", {}
    
    # 验证VIN码格式
    is_valid, error_msg = validate_vin(user_input)
    if not is_valid:
        return f"❌ 输入错误: {error_msg}", {}
    
    if not API_URL or not MODEL_NAME or not API_KEY or not client:
        return "环境变量未正确设置，请检查API_URL、MODEL_NAME和API_KEY", {}
    
    # 构建提示词
    prompt = f"""请分析以下VIN码（车架号），并提供详细的解析结果。

用户输入：{user_input}

请按照以下格式返回结果：

## VIN解析
请逐段解析VIN码的每一位含义，格式如：
- 第X位 [字符]：含义说明——详细描述。

## 车辆核心信息
请提供以下信息：
- 品牌/车型：
- 底盘代号：
- 发动机：
- 变速箱：
- 驱动形式：
- 车身：
- 产地：
- 年款：

请确保信息准确、详细。"""
    
    # 重试机制
    max_retries = 3
    retry_delay = 5  # 重试间隔秒数
    
    for attempt in range(max_retries):
        try:
            # 使用OpenAI库调用API
            response = client.chat.completions.create(
                model=MODEL_NAME,
                messages=[
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=2000
            )
            
            # 获取响应内容
            content = response.choices[0].message.content
            
            # 清理markdown语法
            content = content.replace('**', '')  # 移除粗体标记
            content = content.replace('__', '')  # 移除另一种粗体标记
            content = content.replace('*', '')   # 移除斜体标记
            content = content.replace('_', '')   # 移除另一种斜体标记
            content = content.replace('`', '')   # 移除代码标记
            
            # 提取VIN解析部分内容
            vin_text = extract_vin_section(content)
            
            # 解析核心信息
            core_info = parse_core_info(content)
            
            return vin_text, core_info
            
        except Exception as e:
            error_msg = str(e)
            # 判断是否为超时或连接错误
            if "timeout" in error_msg.lower() or "timed out" in error_msg.lower() or "connection" in error_msg.lower():
                if attempt < max_retries - 1:
                    # 还有重试机会
                    time.sleep(retry_delay)
                    continue
                else:
                    return f"API连接失败，已重试{max_retries}次。错误信息: {error_msg}", {}
            else:
                if attempt < max_retries - 1:
                    # 还有重试机会
                    time.sleep(retry_delay)
                    continue
                else:
                    return f"API调用失败: {error_msg}", {}
    
    return "未知错误", {}

def extract_vin_section(content):
    """
    提取VIN解析部分的内容，去除标题
    支持VIN码解析和车型名称解析两种情况
    """
    lines = content.split('\n')
    vin_section = []
    in_vin_section = False
    found_vin_title = False
    
    for line in lines:
        stripped_line = line.strip()
        
        # 检测VIN解析标题（多种格式）
        if 'VIN解析' in stripped_line or 'VIN 逐段解析' in stripped_line:
            in_vin_section = True
            found_vin_title = True
            continue  # 跳过标题行
        
        # 检测核心信息标题，结束VIN部分
        if '核心信息' in stripped_line or ('车辆' in stripped_line and '信息' in stripped_line and '核心' in stripped_line):
            in_vin_section = False
            continue
        
        # 如果在VIN部分，收集内容
        if in_vin_section:
            # 跳过空行和markdown标题
            if stripped_line and not stripped_line.startswith('#'):
                vin_section.append(stripped_line)
    
    # 如果找到了VIN部分且有内容，返回提取的内容
    if found_vin_title and vin_section:
        return '\n'.join(vin_section)
    
    # 如果没有找到VIN标题，说明可能是车型名称输入
    # 提取核心信息之前的所有内容作为解析结果
    if not found_vin_title:
        all_content = []
        for line in lines:
            stripped_line = line.strip()
            # 遇到核心信息标题就停止
            if '核心信息' in stripped_line or ('车辆' in stripped_line and '信息' in stripped_line and '核心' in stripped_line):
                break
            # 跳过空行和markdown标题
            if stripped_line and not stripped_line.startswith('#'):
                all_content.append(stripped_line)
        
        if all_content:
            return '\n'.join(all_content)
    
    # 如果都没有，返回原始内容
    return content

def parse_vin_details(vin_text):
    """
    解析VIN码详细信息，提取标签和值
    格式：- 第X位 [字符]：含义说明——详细描述
    返回: (details_dict, summary_text)
    """
    import re
    details = {}
    summary_lines = []
    
    lines = vin_text.split('\n')
    
    for line in lines:
        line = line.strip()
        if not line or not line.startswith('-'):
            continue
        
        # 移除开头的 '- '
        content = line[1:].strip()
        
        # 查找第一个冒号的位置
        colon_pos = content.find('：')
        if colon_pos == -1:
            colon_pos = content.find(':')
        
        if colon_pos == -1:
            continue
        
        # 提取位置信息作为key（第X位 或 第X-Y位）
        # 使用正则表达式匹配 "第X位" 或 "第X-Y位"
        pos_match = re.match(r'(第\d+(-\d+)?位)', content[:colon_pos])
        if pos_match:
            key = pos_match.group(1)
        else:
            # 如果正则匹配失败，使用整个前缀
            key = content[:colon_pos].strip()
        
        # 提取标签（第一个冒号后面的内容）
        label_part = content[colon_pos + 1:].strip()
        
        # 查找破折号的位置（——）
        dash_pos = label_part.find('——')
        if dash_pos == -1:
            # 如果没有破折号，整个作为值
            label = label_part
            value = ""
        else:
            # 分割标签和值
            label = label_part[:dash_pos].strip()
            value = label_part[dash_pos + 2:].strip()  # +2 因为——是两个字符
        
        details[key] = {'label': label, 'value': value}
        summary_lines.append(line)
    
    summary_text = '\n'.join(summary_lines)
    return details, summary_text

def parse_core_info(content):
    """
    只解析车辆核心信息
    """
    core_info = {}
    
    lines = content.split('\n')
    current_section = None
    
    for i, line in enumerate(lines):
        line = line.strip()
        
        # 判断当前区域
        if '核心信息' in line or ('车辆' in line and '信息' in line):
            current_section = 'core'
            continue
        
        # 跳过空行和标题行
        if not line or line.startswith('#'):
            continue
        
        # 解析核心信息
        if current_section == 'core':
            # 支持格式：
            # 1. - 字段：值
            # 2. 字段：值
            if line.startswith('-'):
                content_part = line[1:].strip()
            else:
                content_part = line
            
            # 尝试多种分隔符
            if '：' in content_part:
                parts = content_part.split('：', 1)
            elif ':' in content_part:
                parts = content_part.split(':', 1)
            else:
                parts = None
            
            if parts and len(parts) == 2:
                key = parts[0].strip()
                value = parts[1].strip()
                # 标准化key的名称
                key_mapping = {
                    '品牌/车型': '品牌/车型',
                    '品牌': '品牌/车型',
                    '车型': '品牌/车型',
                    '底盘代号': '底盘代号',
                    '底盘': '底盘代号',
                    '发动机': '发动机',
                    '变速箱': '变速箱',
                    '驱动形式': '驱动形式',
                    '驱动': '驱动形式',
                    '车身': '车身',
                    '产地': '产地',
                    '年款': '年款',
                    '年份': '年款'
                }
                standard_key = key_mapping.get(key, key)
                core_info[standard_key] = value
    
    return core_info

def create_interface():
    """
    创建Gradio界面
    """
    # 自定义CSS样式
    custom_css = """
    .gradio-container {
        font-family: 'Microsoft YaHei', 'SimHei', Arial, sans-serif !important;
    }
    .main-title {
        text-align: center;
        color: #2c3e50;
        font-size: 28px;
        font-weight: bold;
        margin-bottom: 10px;
    }
    .section-title {
        color: #34495e;
        font-size: 20px;
        font-weight: bold;
        margin-top: 20px;
        margin-bottom: 10px;
        border-bottom: 2px solid #3498db;
        padding-bottom: 5px;
    }
    .input-box {
        border: 2px solid #3498db !important;
        border-radius: 8px !important;
    }
    .info-box {
        background-color: #f8f9fa !important;
        border: 1px solid #dee2e6 !important;
        border-radius: 6px !important;
    }
    .left-panel {
        background-color: #ffffff;
        padding: 20px;
        border-radius: 10px;
        box-shadow: 0 2px 10px rgba(0,0,0,0.1);
    }
    .right-panel {
        background-color: #ffffff;
        padding: 20px;
        border-radius: 10px;
        box-shadow: 0 2px 10px rgba(0,0,0,0.1);
    }
    """
    
    with gr.Blocks(css=custom_css, title="车辆信息查询系统") as demo:
        # 标题
        gr.HTML("""
            <div class="main-title">
                🚗 车辆信息查询系统
            </div>
            <p style="text-align: center; color: #7f8c8d; font-size: 14px;">
                输入车架号(VIN码)，获取详细车辆信息
            </p>
        """)
        
        # 左右布局
        with gr.Row():
            # 左侧：输入区域
            with gr.Column(scale=1, elem_classes=["left-panel"]):
                gr.HTML('<div class="section-title">📝 输入查询</div>')
                
                user_input = gr.Textbox(
                    label="请输入车架号(VIN码前11位)",
                    placeholder="例如：LSGGF52X3AF",
                    lines=3,
                    elem_classes=["input-box"]
                )
                
                query_btn = gr.Button(
                    "🔍 查询车辆信息",
                    variant="primary",
                    size="lg"
                )
                
                # 添加使用说明
                gr.HTML("""
                    <div style="margin-top: 20px; padding: 15px; background-color: #e8f4f8; border-radius: 8px;">
                        <h4 style="color: #2980b9; margin-bottom: 10px;">💡 使用说明</h4>
                        <ul style="color: #34495e; font-size: 13px; line-height: 1.8;">
                            <li>请输入VIN码（车架号）的前11位</li>
                            <li>VIN码只能包含数字和字母（不含I、O、Q）</li>
                            <li>VIN码可在车辆行驶证上找到</li>
                            <li>点击查询按钮或按回车键查询</li>
                        </ul>
                    </div>
                """)
            
            # 右侧：结果显示区域
            with gr.Column(scale=2, elem_classes=["right-panel"]):
                gr.HTML('<div class="section-title">📊 查询结果</div>')
                
                # 使用页签显示车辆信息解析结果
                with gr.Tabs() as tabs:
                    # 车辆型号解析页签 - 只保留一个文本框
                    with gr.TabItem("📋 车辆型号解析"):
                        vin_summary = gr.Textbox(
                            label="",
                            value="",
                            lines=15,
                            interactive=False,
                            elem_classes=["info-box"]
                        )
                    
                    # 车辆核心信息页签
                    with gr.TabItem("🚙 车辆核心信息"):
                        core_fields = {}
                        core_labels = [
                            "品牌/车型", "底盘代号", "发动机", 
                            "变速箱", "驱动形式", "车身",
                            "产地", "年款"
                        ]
                        
                        for label in core_labels:
                            core_fields[label] = gr.Textbox(
                                label=label,
                                value="",
                                interactive=False,
                                elem_classes=["info-box"]
                            )
        
        # 绑定查询事件
        def on_query(input_text):
            # 实际查询 - vin_text是清理后的原始文本
            vin_text, core_info = query_vehicle_info(input_text)
            
            # 检查是否是错误信息（core_info为空且vin_text包含错误提示）
            if not core_info and vin_text:
                # 直接显示错误信息
                return [vin_text] + [""] * len(core_labels)
            
            # 解析VIN详细信息，获取汇总文本
            vin_details, summary_text = parse_vin_details(vin_text)
            
            # 准备核心信息输出
            core_outputs = {}
            for label in core_labels:
                # 尝试直接匹配
                if label in core_info:
                    core_outputs[label] = core_info[label]
                else:
                    # 尝试模糊匹配
                    found = False
                    for key, value in core_info.items():
                        if label in key or key in label:
                            core_outputs[label] = value
                            found = True
                            break
                    if not found:
                        core_outputs[label] = ""
            
            return [summary_text] + list(core_outputs.values())
        
        # 设置输出组件列表
        output_components = [vin_summary] + list(core_fields.values())
        
        query_btn.click(
            fn=on_query,
            inputs=[user_input],
            outputs=output_components
        )
        
        # 回车键也可以触发查询
        user_input.submit(
            fn=on_query,
            inputs=[user_input],
            outputs=output_components
        )
    
    return demo

if __name__ == "__main__":
    # 检查环境变量
    if not API_URL or not MODEL_NAME or not API_KEY:
        print("警告：请确保设置了以下环境变量：")
        print("  - API_URL: API基础地址")
        print("  - MODEL_NAME: 模型名称")
        print("  - API_KEY: API密钥")
        print("\n可以通过 run.sh 或 run.bat 脚本设置环境变量并启动应用")
    
    demo = create_interface()
    demo.launch(
        server_name="0.0.0.0",
        server_port=7860,
        share=False,
        show_error=True,
        # 增加最大线程数
        max_threads=40
    )
