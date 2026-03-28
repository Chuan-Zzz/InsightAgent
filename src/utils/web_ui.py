"""
Gradio Web UI 工具模块
"""

import os
import re
from datetime import datetime
from typing import AsyncGenerator, List, Tuple

THEME = """
/* 自定义主题样式 */
.gradio-container {
    font-family: 'Microsoft YaHei', -apple-system, BlinkMacSystemFont, sans-serif !important;
}

/* 标题样式 */
.title-container {
    text-align: center;
    padding: 20px;
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    border-radius: 15px;
    margin-bottom: 20px;
    color: white;
}

.title-container h1 {
    font-size: 2em;
    margin-bottom: 10px;
}

.title-container p {
    opacity: 0.9;
    font-size: 1em;
}

/* 聊天气泡样式 */
.message.user {
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%) !important;
    color: white !important;
}

.message.bot {
    background: #f8f9fa !important;
    color: #333 !important;
}

/* 按钮样式 */
.primary-btn {
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%) !important;
    border: none !important;
}

/* 进度条样式 */
.progress-bar {
    background: linear-gradient(90deg, #667eea, #764ba2, #f093fb) !important;
    background-size: 200% 100% !important;
    animation: gradient 2s ease infinite !important;
}

@keyframes gradient {
    0% { background-position: 0% 50%; }
    50% { background-position: 100% 50%; }
    100% { background-position: 0% 50%; }
}

/* 卡片样式 */
.card {
    border-radius: 15px !important;
    box-shadow: 0 4px 15px rgba(0,0,0,0.1) !important;
}

/* 状态指示器 */
.status-indicator {
    display: inline-block;
    width: 10px;
    height: 10px;
    border-radius: 50%;
    margin-right: 8px;
    animation: pulse 1.5s infinite;
}

.status-running {
    background: #28a745;
}

.status-idle {
    background: #6c757d;
}

@keyframes pulse {
    0% { opacity: 1; }
    50% { opacity: 0.5; }
    100% { opacity: 1; }
}
"""

CSS = """
.contain { max-width: 1200px !important; margin: auto !important; }
.header { text-align: center; margin-bottom: 20px; }
.header h1 { 
    font-size: 2.2em; 
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    margin-bottom: 10px;
}
.header p { color: #666; font-size: 1em; }
.footer { text-align: center; margin-top: 20px; color: #999; font-size: 0.85em; }
.status-box { 
    background: #f8f9fa; 
    border-radius: 10px; 
    padding: 15px; 
    margin: 10px 0;
    border-left: 4px solid #667eea;
}
.example-box { 
    background: linear-gradient(135deg, #f5f7fa 0%, #e4e8ec 100%);
    border-radius: 10px;
    padding: 15px;
    margin: 10px 0;
}
"""

EXAMPLES = [
    "帮我搜索近一周伊朗局势的新闻微博",
    "帮我搜索近一个月迪丽热巴的微博",
    "帮我搜索近三天人工智能的热门微博",
    "帮我搜索近两周特斯拉的原创微博",
]

WELCOME_MESSAGE = """
👋 欢迎使用微博搜索分析 Agent！

我可以帮你：
- 🔍 **搜索微博**：根据关键词、时间范围、微博类型搜索
- 📊 **数据分析**：自动分析互动数据、时间分布、地域分布等
- 📈 **可视化报告**：生成 HTML 交互报告，包含多种图表

**使用示例**：
- `帮我搜索近一周伊朗局势的新闻微博`
- `帮我搜索近一个月迪丽热巴的微博`

请输入你想搜索的内容 👇
"""


def format_timestamp() -> str:
    return datetime.now().strftime("%H:%M:%S")


def parse_progress_message(message: str) -> Tuple[str, str]:
    if "[Search]" in message:
        return "🔍 搜索中", message.replace("[Search]", "").strip()
    elif "[IP]" in message:
        return "📍 获取IP", message.replace("[IP]", "").strip()
    elif "[TimeRange]" in message:
        return "⏰ 时间范围", message.replace("[TimeRange]", "").strip()
    elif "[WeiboType]" in message:
        return "📝 微博类型", message.replace("[WeiboType]", "").strip()
    elif "分析" in message:
        return "📊 分析中", message.strip()
    else:
        return "⚙️ 处理中", message.strip()


def get_report_files(data_dir: str = "src/data") -> List[str]:
    report_files = []
    
    if not os.path.exists(data_dir):
        return report_files
    
    for keyword_dir in os.listdir(data_dir):
        keyword_path = os.path.join(data_dir, keyword_dir)
        if os.path.isdir(keyword_path):
            for file in os.listdir(keyword_path):
                if file.endswith(".html") and "analysis_report" in file:
                    full_path = os.path.join(keyword_path, file)
                    report_files.append(full_path)
    
    report_files.sort(key=lambda x: os.path.getmtime(x), reverse=True)
    return report_files[:10]


def format_file_size(file_path: str) -> str:
    size = os.path.getsize(file_path)
    if size < 1024:
        return f"{size} B"
    elif size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    else:
        return f"{size / (1024 * 1024):.1f} MB"
