# 🔮 InsightAgent

<div align="center">

[![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![LangGraph](https://img.shields.io/badge/LangGraph-0.0.1+-green.svg)](https://github.com/langchain-ai/langgraph)
[![Gradio](https://img.shields.io/badge/Gradio-4.0+-orange.svg)](https://gradio.app/)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**InsightAgent** - 智能数据洞察代理，从数据中发现价值

基于 LangGraph 构建的多功能数据采集与分析 Agent 系统

[功能特点](#-功能特点) • [快速开始](#-快速开始) • [使用示例](#-使用示例) • [架构设计](#-架构设计)

</div>

---

## ✨ 功能特点

- 🔍 **智能搜索** - 根据用户输入自动提取关键词、时间范围、类型参数
- 📊 **数据分析** - 自动分析互动数据、时间分布、地域分布等
- 📈 **可视化报告** - 生成 HTML 交互报告，包含多种图表
- 💾 **数据导出** - 支持 CSV、JSON、Markdown 格式
- 🌊 **流式输出** - 实时显示处理进度和 LLM 回复
- 🎨 **Web UI** - 简洁优雅的 Gradio 界面，支持实时交互
- 🧠 **记忆系统** - 支持短期记忆和长期记忆，记住用户偏好
- 🤖 **HITL 支持** - Human-in-the-Loop 工具调用确认
- 🔌 **可扩展** - 模块化设计，易于添加新的数据源和分析工具

## 📦 项目结构

```
insight-agent/
├── src/
│   ├── graph/                    # LangGraph 状态图
│   │   ├── graph.py              # 主图定义
│   │   ├── nodes.py              # 节点实现
│   │   └── llm.py                # LLM 配置
│   ├── tools/                    # 工具模块
│   │   ├── weibo_search_tool.py  # 微博搜索
│   │   └── weibo_analyzer.py     # 数据分析
│   ├── memory/                   # 记忆模块
│   │   ├── long_term_memory.py   # 长期记忆 (SQLite)
│   │   └── short_term_memory.py  # 短期记忆
│   ├── hitl/                     # Human-in-the-Loop
│   │   └── __init__.py           # HITL 实现
│   ├── utils/                    # 工具函数
│   │   └── web_ui.py             # UI 样式
│   ├── app.py                    # Gradio Web UI 入口
│   └── main.py                   # 命令行入口
├── docs/                         # 文档
├── data/                         # 数据目录 (gitignore)
├── .env.example                  # 环境变量模板
├── requirements.txt              # 依赖
├── LICENSE                       # 许可证
└── README.md                     # 说明文档
```

## 🚀 快速开始

### 1. 克隆项目

```bash
git clone https://github.com/yourusername/insight-agent.git
cd insight-agent
```

### 2. 创建虚拟环境

```bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或
venv\Scripts\activate     # Windows
```

### 3. 安装依赖

```bash
pip install -r requirements.txt
```

### 4. 配置环境变量

```bash
cp .env.example .env
```

编辑 `.env` 文件，配置以下内容：

| 变量 | 说明 | 获取方式 |
|------|------|----------|
| `WEIBO_COOKIE` | 微博 Cookie | [查看教程](#获取微博-cookie) |
| `api_key` | 通义千问 API Key | [阿里云 DashScope](https://dashscope.console.aliyun.com/) |

### 5. 运行程序

**Web UI 模式**：
```bash
python src/app.py
```

**命令行模式**：
```bash
python src/main.py
```

## 📖 使用示例

### 智能搜索

```
用户：帮我搜索近一个月伊朗局势的新闻微博

[Search] 正在搜索关键词：伊朗局势
[Search] 微博类型：媒体微博
[Search] 时间范围：30 天
✅ 成功搜索 1234 条微博
```

### 数据分析

```
用户：分析一下数据

📊 分析完成！

基础统计：
- 总微博数：1234 条
- 总互动数：56789 次
- 平均互动数：46 次

报告文件已生成：
- analysis_report_*.html
- analysis_report_*.md
```

### 智能对话

```
用户：我叫川
AI：你好呀，川！很高兴认识你～

用户：我叫什么？
AI：你叫川呀！有什么我可以帮你的吗？
```

## 🏗️ 架构设计

### Agent 工作流

```
┌─────────┐     ┌──────────┐     ┌───────────┐     ┌────────┐
│ router  │ ──► │ crawler  │ ──► │ analyzer  │ ──► │ memory │ ──► END
└─────────┘     └──────────┘     └───────────┘     └────────┘
     │
     └──────────────────────────────────────► ┌────────┐
                                               │  chat  │ ──► END
                                               └────────┘
```

### 节点说明

| 节点 | 功能 | 说明 |
|------|------|------|
| **router** | 路由决策 | 使用 LLM 判断用户意图 |
| **crawler** | 微博搜索 | 智能提取参数，执行搜索 |
| **analyzer** | 数据分析 | 生成可视化报告 |
| **memory** | 记忆存储 | 保存搜索/分析历史 |
| **chat** | 普通对话 | 处理非任务类对话 |

### 智能参数提取

Agent 会根据用户输入自动提取搜索参数：

| 用户输入 | 提取结果 |
|----------|----------|
| "近一个月" | 时间范围：30 天 |
| "新闻微博" | 微博类型：媒体微博(5) |
| "有图片的" | 内容筛选：包含图片(1) |
| "原创微博" | 微博类型：原创微博(1) |

## 📊 可视化报告

HTML 报告包含以下图表：

| 图表 | 类型 | 说明 |
|------|------|------|
| 互动数据对比 | 柱状图 | 转发/评论/点赞对比 |
| 互动构成比例 | 饼图 | 互动类型占比 |
| 按星期发布分布 | 柱状图 | 周一至周日发布量 |
| 24 小时发布分布 | 折线图 | 各时段发布趋势 |
| IP 属地 Top10 | 柱状图 | 地域排名 |
| 热门话题 Top10 | 柱状图 | 话题排名 |
| IP 属地空间分布 | 中国地图 | 省份热力图 |
| 话题词云 | 词云图 | 话题可视化 |
| 转发关系网络 | 力导向图 | 转发关系网络 |

## 🔧 配置说明

### 获取微博 Cookie

1. 浏览器打开 https://weibo.com/
2. 登录账号
3. 按 F12 打开开发者工具
4. Network → 任意请求 → Headers → Request Headers
5. 复制 Cookie 值

### 环境变量

| 变量 | 必填 | 说明 |
|------|------|------|
| `WEIBO_COOKIE` | ✅ | 微博登录 Cookie |
| `api_key` | ✅ | 通义千问 API Key |
| `base_url` | ❌ | API 地址（默认阿里云） |
| `HITL_AUTO_CONFIRM` | ❌ | 自动确认工具调用 |
| `LOG_LEVEL` | ❌ | 日志级别 |

## 🛡️ 注意事项

1. 请合法使用爬虫，遵守微博 robots.txt 协议
2. 控制爬取频率，避免对服务器造成压力
3. 仅用于学习和研究目的
4. 不要将 Cookie 和 API Key 提交到公开仓库

## 📝 更新日志

### v1.0.0 (2026-03-28)

- ✨ 初始版本发布
- 🔍 支持智能数据搜索（微博）
- 📊 支持数据分析和可视化
- 🧠 支持长期/短期记忆
- 🎨 简洁优雅的 Web UI
- 🌊 流式输出支持
- 🔌 模块化架构，易于扩展

## 📄 许可证

本项目采用 [MIT License](LICENSE) 许可证。

## 🤝 贡献

欢迎提交 Issue 和 Pull Request！

---

<div align="center">

**InsightAgent** - 从数据中发现洞察

Made with ❤️ by [Chuan](https://github.com/yourusername)

</div>
