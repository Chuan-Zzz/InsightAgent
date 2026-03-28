"""
微博搜索分析 Agent - 豆包风格清新界面
"""

import os
import sys
import asyncio
from datetime import datetime
from typing import List, Dict, Any
import shutil
import tempfile

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

import gradio as gr
from src.graph.graph import run_agent_stream
from src.graph.nodes import extract_keyword
from src.memory import init_long_term_memory

DB_PATH = os.path.join(PROJECT_ROOT, "data", "long_term_memory.db")
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
init_long_term_memory(DB_PATH)

running_tasks = {}

CUSTOM_CSS = """
/* 全局背景 */
.gradio-container {
    background: linear-gradient(180deg, #fef9fe 0%, #f0f5ff 100%) !important;
    min-height: 100vh !important;
}

body {
    background: linear-gradient(180deg, #fef9fe 0%, #f0f5ff 100%);
}

/* 主容器 */
.main-wrapper {
    max-width: 900px;
    margin: 0 auto;
    padding: 20px;
}

/* 头部 */
.app-header {
    text-align: center;
    padding: 30px 20px;
}

.app-header h1 {
    font-size: 32px;
    font-weight: 700;
    background: linear-gradient(135deg, #6B5CE7 0%, #a855f0 50%, #ff6b9d 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
    margin-bottom: 8px !important;
}

.app-header .subtitle {
    color: #888;
    font-size: 14px;
}

/* 聊天机器人容器 */
.chatbot-wrapper {
    background: white;
    border-radius: 16px;
    box-shadow: 0 2px 12px rgba(107, 92, 231, 0.06);
    overflow: hidden;
    border: 1px solid #f0f0f0;
}

.chat-container {
    background: white;
    border-radius: 16px;
    box-shadow: 0 2px 12px rgba(107, 92, 231, 0.06);
    margin-bottom: 12px;
    border: 1px solid #f0f0f0;
}

.chatbot-container {
    background: white !important;
    min-height: 400px !important;
    max-height: 600px !important;
    overflow-y: auto !important;
    padding: 16px !important;
}

/* 消息气泡 */
.chatbot .user-row {
    justify-content: flex-end !important;
    margin: 12px 0 !important;
}

.chatbot .bot-row {
    justify-content: flex-start !important;
    margin: 12px 0 !important;
}

/* 用户消息 - 渐变紫色 */
.chatbot .user-row .message {
    background: linear-gradient(135deg, #6B5CE7 0%, #a855f0 100%) !important;
    color: white !important;
    border-radius: 20px 20px 4px 20px !important;
    padding: 14px 20px !important;
    max-width: 75% !important;
    font-size: 15px !important;
    line-height: 1.5 !important;
    box-shadow: 0 2px 12px rgba(107, 92, 231, 0.2) !important;
    border: none !important;
}

/* AI 消息 - 白色卡片 */
.chatbot .bot-row .message {
    background: white !important;
    color: #333 !important;
    border-radius: 20px 20px 20px 4px !important;
    padding: 16px 20px !important;
    max-width: 85% !important;
    font-size: 15px !important;
    line-height: 1.6 !important;
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06) !important;
    border: 1px solid #f0f0f0 !important;
}

/* Markdown 样式 */
.message.markdown h1,
.message.markdown h2,
.message.markdown h3 {
    color: #6B5CE7 !important;
    margin-top: 12px !important;
    margin-bottom: 8px !important;
}

.message.markdown p {
    margin-bottom: 10px !important;
}

.message.markdown ul,
.message.markdown ol {
    margin-bottom: 10px !important;
    padding-left: 20px !important;
}

.message.markdown li {
    margin-bottom: 4px !important;
}

.message.markdown strong {
    color: #6B5CE7 !important;
    font-weight: 600 !important;
}

.message.markdown code {
    background: #f5f3ff !important;
    color: #6B5CE7 !important;
    padding: 2px 8px !important;
    border-radius: 6px !important;
    font-size: 0.9em !important;
}

.message.markdown pre {
    background: #2d2d3a !important;
    border-radius: 12px !important;
    padding: 16px !important;
    margin: 12px 0 !important;
    overflow-x: auto !important;
}

.message.markdown pre code {
    background: transparent !important;
    color: #e8e8f0 !important;
}

/* 输入区域 */
.input-section {
    background: white;
    border-radius: 16px;
    padding: 12px 16px;
    box-shadow: 0 2px 12px rgba(107, 92, 231, 0.06);
    border: 1px solid #f0f0f0;
    margin-bottom: 20px;
}

.input-section .message-input textarea {
    background: #f8f9ff !important;
    border: 1px solid #e8e8f0 !important;
    border-radius: 12px !important;
    padding: 12px 16px !important;
    font-size: 14px !important;
    color: #333 !important;
    resize: none !important;
    min-height: 44px !important;
    max-height: 120px !important;
    transition: all 0.2s ease !important;
    line-height: 1.5 !important;
}

.input-section .message-input textarea:focus {
    background: white !important;
    border-color: #6B5CE7 !important;
    box-shadow: 0 0 0 3px rgba(107, 92, 231, 0.1) !important;
}

.input-section .message-input textarea::placeholder {
    color: #aaa !important;
}

/* 发送按钮 */
.send-btn {
    background: linear-gradient(135deg, #6B5CE7 0%, #a855f0 100%) !important;
    color: white !important;
    border-radius: 12px !important;
    height: 40px !important;
    width: 100% !important;
    padding: 0 24px !important;
    font-size: 14px !important;
    border: none !important;
    box-shadow: 0 2px 8px rgba(107, 92, 231, 0.2) !important;
    transition: all 0.2s ease !important;
    cursor: pointer !important;
    margin-top: 8px !important;
}

.send-btn:hover {
    transform: translateY(-1px) !important;
    box-shadow: 0 4px 12px rgba(107, 92, 231, 0.3) !important;
}

.send-btn:active {
    transform: translateY(0) !important;
}

/* 示例提示词 */
.example-chips {
    display: flex;
    gap: 10px;
    flex-wrap: wrap;
    padding: 15px 0;
}

.example-chip {
    background: white;
    border: 1px solid #e8e8f0;
    border-radius: 20px;
    padding: 10px 18px;
    font-size: 14px;
    color: #555;
    cursor: pointer;
    transition: all 0.2s ease;
    display: inline-block;
}

.example-chip:hover {
    background: linear-gradient(135deg, #6B5CE7 0%, #a855f0 100%);
    color: white;
    border-color: transparent;
    transform: translateY(-2px);
    box-shadow: 0 4px 12px rgba(107, 92, 231, 0.2);
}

/* 文件下载区域 */
.files-section {
    background: white;
    border-radius: 20px;
    padding: 20px;
    margin-top: 20px;
    box-shadow: 0 4px 24px rgba(107, 92, 231, 0.08);
}

.files-section h3 {
    color: #6B5CE7;
    font-size: 16px;
    font-weight: 600;
    margin-bottom: 15px;
    display: flex;
    align-items: center;
    gap: 8px;
}

.file-item {
    display: flex;
    align-items: center;
    padding: 12px 15px;
    background: #fafaff;
    border-radius: 12px;
    margin-bottom: 10px;
    transition: all 0.2s ease;
    cursor: pointer;
}

.file-item:hover {
    background: #f0f0ff;
    transform: translateX(5px);
}

.file-icon {
    font-size: 28px;
    margin-right: 12px;
}

.file-info {
    flex: 1;
}

.file-name {
    color: #333;
    font-weight: 500;
    font-size: 14px;
}

.file-meta {
    color: #999;
    font-size: 12px;
    margin-top: 3px;
}

.download-btn {
    background: linear-gradient(135deg, #6B5CE7 0%, #a855f0 100%);
    color: white;
    border: none;
    border-radius: 8px;
    padding: 6px 14px;
    font-size: 12px;
    cursor: pointer;
    transition: all 0.2s;
}

.download-btn:hover {
    opacity: 0.85;
    transform: scale(1.05);
}

/* 状态指示 */
.status-badge {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 6px 12px;
    border-radius: 20px;
    font-size: 12px;
    font-weight: 500;
}

.status-running {
    background: #e8f4ff;
    color: #0077ff;
}

.status-completed {
    background: #e8fff0;
    color: #00aa55;
}

/* 思考状态 */
.thinking-dots {
    display: flex;
    gap: 6px;
    padding: 10px 0;
}

.thinking-dot {
    width: 8px;
    height: 8px;
    background: #6B5CE7;
    border-radius: 50%;
    animation: bounce 1.4s infinite ease-in-out;
}

.thinking-dot:nth-child(1) { animation-delay: -0.32s; }
.thinking-dot:nth-child(2) { animation-delay: -0.16s; }

@keyframes bounce {
    0%, 80%, 100% { transform: scale(0.6); opacity: 0.5; }
    40% { transform: scale(1); opacity: 1; }
}

/* 隐藏滚动条但保留功能 */
.chatbot-container::-webkit-scrollbar {
    width: 6px;
}

.chatbot-container::-webkit-scrollbar-track {
    background: transparent;
}

.chatbot-container::-webkit-scrollbar-thumb {
    background: #d0d0e0;
    border-radius: 3px;
}

.chatbot-container::-webkit-scrollbar-thumb:hover {
    background: #a855f0;
}

/* 头像 */
.chatbot .avatar-container img {
    border-radius: 12px !important;
    box-shadow: 0 2px 8px rgba(0,0,0,0.1);
}

/* 工具调用卡片 */
.tool-card {
    background: linear-gradient(135deg, #f8f9ff 0%, #fff8ff 100%);
    border: 1px solid #e8e8f0;
    border-radius: 12px;
    padding: 12px 16px;
    margin: 10px 0;
}

.tool-card-header {
    display: flex;
    align-items: center;
    gap: 8px;
    color: #6B5CE7;
    font-weight: 600;
    font-size: 13px;
    margin-bottom: 8px;
}

.tool-card-content {
    color: #666;
    font-size: 12px;
    font-family: 'Consolas', monospace;
    background: white;
    padding: 8px 12px;
    border-radius: 8px;
}
"""

# 全局 JavaScript 脚本
GLOBAL_JS = """
<script>
// 全局文件路径存储
window.chatFilePaths = window.chatFilePaths || {};

// 下载函数
function downloadFileFromChat(filePath) {
    console.log('Downloading:', filePath);
    var downloadUrl = window.location.origin + '/file=' + encodeURIComponent(filePath);
    console.log('URL:', downloadUrl);
    window.open(downloadUrl, '_blank');
}
</script>
"""

EXAMPLE_PROMPTS = [
    "🔍 帮我搜索近一周伊朗局势的新闻微博",
    "📊 帮我搜索近一个月迪丽热巴的微博",
    "📈 帮我搜索近三天人工智能的热门微博",
    "🎯 帮我搜索近两周特斯拉的原创微博",
]


def get_latest_files(data_dir: str = "src/data", limit: int = 20) -> List[Dict]:
    """获取最新的报告文件"""
    files = []

    # 使用绝对路径
    base_dir = os.path.join(PROJECT_ROOT, data_dir)
    if not os.path.exists(base_dir):
        return files

    for keyword_dir in sorted(os.listdir(base_dir), reverse=True):
        keyword_path = os.path.join(base_dir, keyword_dir)
        if os.path.isdir(keyword_path):
            for file in sorted(os.listdir(keyword_path), reverse=True):
                if file.endswith(('.html', '.md', '.json', '.csv')):
                    full_path = os.path.join(keyword_path, file)
                    file_type = file.split('.')[-1]
                    size = os.path.getsize(full_path)
                    if size < 1024:
                        size_str = f"{size} B"
                    elif size < 1024 * 1024:
                        size_str = f"{size / 1024:.1f} KB"
                    else:
                        size_str = f"{size / (1024 * 1024):.1f} MB"

                    files.append({
                        "path": full_path,  # 绝对路径
                        "relative_path": os.path.relpath(full_path, PROJECT_ROOT),
                        "name": file,
                        "keyword": keyword_dir,
                        "type": file_type,
                        "size": size_str,
                    })
                    if len(files) >= limit:
                        return files
    return files


def format_file_name(name: str) -> str:
    """美化文件名"""
    if name.startswith("analysis_report"):
        return "📊 分析报告." + name.split('.')[-1]
    elif name.startswith("analysis_data"):
        return "📈 分析数据." + name.split('.')[-1]
    elif name.startswith("weibo_"):
        return "📋 微博数据." + name.split('.')[-1]
    return name


def create_files_html(files: List[Dict]) -> str:
    """生成文件列表 HTML"""
    if not files:
        return '<div style="color: #999; text-align: center; padding: 20px;">暂无报告文件，执行搜索任务后文件将显示在这里</div>'

    icons = {"html": "📄", "md": "📝", "json": "📊", "csv": "📋"}
    html = '<div>'
    for i, f in enumerate(files):
        icon = icons.get(f["type"], "📁")
        display_name = format_file_name(f["name"])
        # 使用相对路径，转换为正斜杠
        rel_path = f["relative_path"].replace("\\", "/")
        # 使用绝对路径进行下载
        abs_path = f["path"].replace("\\", "/")
        # 使用 onclick 触发下载，通过 Gradio 的 download_file 函数
        html += f'''
        <div class="file-item" onclick="downloadFile({i})" style="cursor: pointer;">
            <span class="file-icon">{icon}</span>
            <div class="file-info">
                <div class="file-name">{display_name}</div>
                <div class="file-meta">{f["keyword"]} · {f["size"]}</div>
            </div>
            <button class="download-btn" onclick="event.stopPropagation(); downloadFile({i})">下载</button>
        </div>
        <input type="hidden" id="file-path-{i}" value="{abs_path}" />
        '''
    html += '</div>'

    # 添加下载脚本
    html += '''
    <script>
    function downloadFile(index) {
        var filePath = document.getElementById('file-path-' + index).value;
        // 使用 Gradio 的文件下载 API
        window.open('/file=' + encodeURIComponent(filePath), '_blank');
    }
    </script>
    '''
    return html


def create_file_download_html(files: List[Dict]) -> str:
    """生成聊天框中的文件下载卡片 HTML - 使用绝对路径（正斜杠）"""
    import urllib.parse

    if not files:
        return ""

    icons = {"html": "📄", "md": "📝", "json": "📊", "csv": "📋"}

    html = '<div style="margin-top: 16px; padding: 16px; background: linear-gradient(135deg, #f8f9ff 0%, #fff8ff 100%); border-radius: 12px; border: 1px solid #e8e8f0;">'
    html += '<div style="color: #6B5CE7; font-weight: 600; font-size: 14px; margin-bottom: 12px; display: flex; align-items: center; gap: 8px;">'
    html += '<span>🎉</span><span>任务完成！已生成以下文件：</span></div>'
    html += '<div style="display: flex; flex-direction: column; gap: 8px;">'

    for i, f in enumerate(files):
        icon = icons.get(f["type"], "📁")
        display_name = format_file_name(f["name"])
        # 使用绝对路径，转换为正斜杠，并 URL 编码
        file_path = f["path"].replace("\\", "/")
        download_url = "/file=" + urllib.parse.quote(file_path)
        html += f'''
        <a href="{download_url}" target="_blank" style="display: flex; align-items: center; gap: 12px; padding: 10px 14px; background: white; border-radius: 10px; border: 1px solid #e8e8f0; text-decoration: none; color: #333; transition: all 0.2s ease;" onmouseover="this.style.boxShadow='0 2px 8px rgba(107,92,231,0.15)'; this.style.borderColor='#6B5CE7'; this.style.transform='translateX(4px)'" onmouseout="this.style.boxShadow='none'; this.style.borderColor='#e8e8f0'; this.style.transform='translateX(0)'">
            <span style="font-size: 20px;">{icon}</span>
            <div style="flex: 1;">
                <div style="font-weight: 500; font-size: 13px;">{display_name}</div>
                <div style="color: #999; font-size: 11px;">{f["keyword"]} · {f["size"]}</div>
            </div>
            <span style="background: linear-gradient(135deg, #6B5CE7 0%, #a855f0 100%); color: white; padding: 6px 14px; border-radius: 6px; font-size: 12px; font-weight: 500;">下载</span>
        </a>
        '''

    html += '</div></div>'
    return html


async def handle_message(
    message: str,
    history: List,
    file_list_state: List = None
):
    """处理用户消息 - history 是 tuples 格式 [[user_msg, bot_msg], ...]"""
    if not message.strip():
        yield history, "", file_list_state or []
        return

    # 添加用户消息（tuples 格式：先添加用户消息，bot 消息为空）
    history = list(history) if history else []
    history.append([message, None])
    yield history, "", file_list_state or []

    # 添加 AI 思考状态
    thinking_html = '<div class="thinking-dots"><div class="thinking-dot"></div><div class="thinking-dot"></div><div class="thinking-dot"></div></div>'
    history[-1][1] = thinking_html
    yield history, "", file_list_state or []

    full_response = ""
    is_task_mode = False

    try:
        async for event in run_agent_stream(message):
            event_type = event.get("event", "")

            if event_type == "on_chain_start":
                name = event.get("name", "")
                if name in ["crawler", "analyzer", "router"]:
                    icons = {
                        "crawler": "🔍",
                        "analyzer": "📊",
                        "router": "🤔"
                    }
                    history[-1][1] = f"{icons.get(name, '')} 正在{name}..."
                    if name in ["crawler", "analyzer"]:
                        is_task_mode = True
                    yield history, "", file_list_state or []

            elif event_type == "on_chain_end":
                name = event.get("name", "")
                if name in ["crawler", "analyzer"]:
                    history[-1][1] = f"✅ {name} 完成"
                    yield history, "", file_list_state or []

            elif event_type == "on_chat_model_stream":
                data = event.get("data", {})
                chunk = data.get("chunk")
                if chunk and hasattr(chunk, "content"):
                    content = chunk.content
                    if content:
                        full_response += content
                        history[-1][1] = full_response
                        yield history, "", file_list_state or []

            elif event_type == "on_tool_start":
                name = event.get("name", "")
                if history and history[-1][1]:
                    history[-1][1] = full_response + f"\n\n<div class='tool-card'><div class='tool-card-header'>🔧 调用工具：{name}</div></div>"
                    is_task_mode = True
                    yield history, "", file_list_state or []

            elif event_type == "on_tool_end":
                name = event.get("name", "")
                if history and history[-1][1]:
                    history[-1][1] = full_response + f"\n\n✅ 工具 **{name}** 执行完成"
                    yield history, "", file_list_state or []

        # 任务完成，获取新生成的文件
        files = get_latest_files(limit=10)

        # 只有执行了搜索/分析任务才显示任务完成通知
        if is_task_mode:
            if files:
                full_response += "\n\n✅ 任务已完成！文件已生成，请查看下方下载区域。"
            else:
                full_response += "\n\n✅ 任务已完成！"

        history[-1][1] = full_response if full_response else "✅ 任务已完成！"

        # 返回更新后的文件列表
        file_paths = [f["path"] for f in files]

    except Exception as e:
        history[-1][1] = f"❌ 发生错误：{str(e)}"
        file_paths = file_list_state or []

    yield history, "", file_paths


def create_ui():
    """创建 UI"""
    with gr.Blocks(
        title="InsightAgent",
        css=CUSTOM_CSS,
        theme=gr.themes.Soft(primary_hue="purple", secondary_hue="pink"),
        head=GLOBAL_JS
    ) as ui:

        # 隐藏的文件列表状态
        file_list_state = gr.State(value=[])

        with gr.Column(elem_classes=["main-wrapper"]):

            # 头部
            with gr.Column(elem_classes=["app-header"]):
                gr.Markdown("# 🔮 InsightAgent")
                gr.HTML('<p class="subtitle">智能数据洞察 · 从数据中发现价值</p>')

            # 聊天容器
            with gr.Column(elem_classes=["chat-container"]):
                # 聊天机器人 - 占据主要空间
                chatbot = gr.Chatbot(
                    label="对话",
                    type="tuples",
                    height=500,
                    show_label=False,
                    elem_classes=["chatbot-wrapper"],
                    avatar_images=(None, None),
                    latex_delimiters=[],
                    value=[],
                    sanitize_html=False
                )

                # 当前任务文件下载区域 - 使用 gr.File 组件
                with gr.Column(visible=False) as task_files_container:
                    gr.Markdown("### 📥 本次生成的文件")
                    task_files = gr.File(
                        label="点击下载",
                        file_count="multiple",
                        interactive=False
                    )

            # 输入区域 - 固定在底部
            with gr.Column(elem_classes=["input-section"]):
                msg_input = gr.Textbox(
                    placeholder="有什么可以帮你的吗？～",
                    elem_classes=["message-input"],
                    show_label=False,
                    container=False,
                    lines=2,
                    max_lines=4
                )
                send_btn = gr.Button("发送", elem_classes=["send-btn"])

            # 文件列表 - 使用 gr.File 组件
            with gr.Column(elem_classes=["files-section"]):
                gr.Markdown("### 📁 报告文件")

                # 文件列表 - 使用 File 组件直接显示可下载的文件
                file_list = gr.File(
                    label="可下载文件",
                    file_count="multiple",
                    interactive=False
                )

                refresh_btn = gr.Button("🔄 刷新文件列表", size="sm")

        def update_file_list():
            """更新文件列表"""
            files = get_latest_files()
            if files:
                # 返回文件路径列表
                file_paths = [f["path"] for f in files]
                return gr.update(value=file_paths)
            return gr.update(value=[])

        # 事件绑定 - 使用 submit 和 click 两种方式
        msg_input.submit(
            handle_message,
            inputs=[msg_input, chatbot, file_list_state],
            outputs=[chatbot, msg_input, file_list_state]
        ).then(
            update_file_list,
            outputs=[file_list]
        ).then(
            lambda files: (gr.update(value=files, visible=len(files) > 0), gr.update(visible=len(files) > 0)),
            inputs=[file_list_state],
            outputs=[task_files, task_files_container]
        )

        send_btn.click(
            handle_message,
            inputs=[msg_input, chatbot, file_list_state],
            outputs=[chatbot, msg_input, file_list_state]
        ).then(
            update_file_list,
            outputs=[file_list]
        ).then(
            lambda files: (gr.update(value=files, visible=len(files) > 0), gr.update(visible=len(files) > 0)),
            inputs=[file_list_state],
            outputs=[task_files, task_files_container]
        )

        # 刷新文件列表
        refresh_btn.click(
            update_file_list,
            outputs=[file_list]
        )

        # 页面加载时更新文件列表
        ui.load(update_file_list, outputs=[file_list])

    return ui


if __name__ == "__main__":
    app = create_ui()
    app.launch(
        server_name="0.0.0.0",
        server_port=7887,
        share=False,
        inbrowser=True,
        allowed_paths=[PROJECT_ROOT]
    )
