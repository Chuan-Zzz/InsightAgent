# -*- coding: utf-8 -*-
"""
工具节点模块 - 包含搜索和分析工具节点
"""
import os
import json
import asyncio
from datetime import datetime, timedelta
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from src.tools.weibo_search_tool import SearchConfig, run_search, save_to_csv
from src.tools.weibo_analyzer import analyze_weibo_data
from src.graph.llm import llm
from src.hitl import confirm_tool_call, HITLMode, get_hitl_manager
from src.memory import get_long_term_memory

DEFAULT_USER_ID = "default_user"


def extract_keyword(user_message: str) -> str:
    """使用 LLM 从用户消息中提取关键词"""
    system_prompt = SystemMessage(content="""你是一个关键词提取助手。
从用户的微博搜索请求中提取搜索关键词。

规则：
1. 只返回关键词本身，不要返回任何解释或其他内容
2. 如果用户输入不包含明确的关键词，返回"微博热点"
3. 忽略"帮我"、"请"、"爬取"、"搜集"、"收集"、"搜索"、"看一下"、"查一下"等请求词

示例：
用户："帮我搜索迪丽热巴的微博" → 迪丽热巴
用户："搜集伊朗局势的微博" → 伊朗局势
用户："搜索人工智能相关的微博" → 人工智能
用户："最近有什么热门" → 微博热点
用户："看看特斯拉的最新消息" → 特斯拉
""")

    response = llm.invoke([
        system_prompt,
        HumanMessage(content=f"请从以下用户输入中提取微博搜索关键词，只返回关键词本身：{user_message}")
    ])

    keyword = response.content.strip()
    keyword = keyword.replace('"', '').replace("'", '').replace("关键词：", '').replace("关键词:", "").strip()

    print(f"[ExtractKeyword] 原始输入：{user_message}", flush=True)
    print(f"[ExtractKeyword] 提取结果：{keyword}", flush=True)

    return keyword if keyword else "微博热点"


def extract_time_range(user_message: str) -> int:
    """从用户消息中提取时间范围（天数）"""
    import re
    
    patterns = [
        (r'近?(\d+)个?月', lambda m: int(m.group(1)) * 30),
        (r'近?(\d+)周', lambda m: int(m.group(1)) * 7),
        (r'近?(\d+)天', lambda m: int(m.group(1))),
        (r'最近一个月', lambda m: 30),
        (r'最近一周', lambda m: 7),
        (r'最近三天', lambda m: 3),
    ]
    
    for pattern, extractor in patterns:
        match = re.search(pattern, user_message)
        if match:
            days = extractor(match)
            print(f"[TimeRange] 从消息中提取时间范围：{days} 天", flush=True)
            return days
    
    return 7


def extract_weibo_type(user_message: str) -> int:
    """使用 LLM 从用户消息中提取微博类型"""
    system_prompt = SystemMessage(content="""你是一个微博搜索参数提取助手。
根据用户请求，判断应该搜索哪种类型的微博。

微博类型代码：
- 0: 全部微博（默认）
- 1: 原创微博（用户强调"原创"、"自己发的"）
- 2: 热门微博（用户强调"热门"、"最火"、"热度高"）
- 3: 关注人微博（用户强调"关注的人"、"我关注的"）
- 4: 认证用户微博（用户强调"认证用户"、"大V"）
- 5: 媒体微博（用户强调"新闻"、"媒体"、"官方报道"、"新闻报道"）
- 6: 观点微博（用户强调"观点"、"评论"、"看法"）

规则：
1. 只返回数字代码（0-6），不要返回任何解释
2. 如果用户请求新闻相关内容，返回 5
3. 如果无法判断，返回 0

示例：
用户："帮我搜索伊朗局势的新闻微博" → 5
用户："搜集关于人工智能的原创微博" → 1
用户："看看最近的热门微博" → 2
用户："搜索特斯拉的新闻报道" → 5
用户："搜索迪丽热巴的微博" → 0
""")

    response = llm.invoke([
        system_prompt,
        HumanMessage(content=f"请分析用户请求，返回微博类型代码：{user_message}")
    ])

    try:
        weibo_type = int(response.content.strip().replace('"', '').replace("'", ""))
        if 0 <= weibo_type <= 6:
            print(f"[WeiboType] 提取微博类型：{weibo_type}", flush=True)
            return weibo_type
    except:
        pass
    
    return 0


def extract_contain_type(user_message: str) -> int:
    """使用 LLM 从用户消息中提取内容筛选类型"""
    system_prompt = SystemMessage(content="""你是一个微博搜索参数提取助手。
根据用户请求，判断应该筛选包含什么内容的微博。

内容类型代码：
- 0: 不筛选，获取全部微博（默认）
- 1: 包含图片的微博（用户强调"图片"、"照片"、"有图"）
- 2: 包含视频的微博（用户强调"视频"、"有视频"）
- 3: 包含音乐的微博（用户强调"音乐"、"歌曲"）
- 4: 包含短链接的微博（用户强调"链接"）

规则：
1. 只返回数字代码（0-4），不要返回任何解释
2. 如果无法判断，返回 0

示例：
用户："搜索有图片的微博" → 1
用户："搜集包含视频的内容" → 2
用户："搜索伊朗局势的新闻" → 0
用户："找带图的微博" → 1
""")

    response = llm.invoke([
        system_prompt,
        HumanMessage(content=f"请分析用户请求，返回内容筛选类型代码：{user_message}")
    ])

    try:
        contain_type = int(response.content.strip().replace('"', '').replace("'", ""))
        if 0 <= contain_type <= 4:
            print(f"[ContainType] 提取内容筛选类型：{contain_type}", flush=True)
            return contain_type
    except:
        pass
    
    return 0


def get_cookie() -> str:
    """获取微博 Cookie"""
    cookie = os.getenv("WEIBO_COOKIE", "") or os.getenv("weibo_cookie", "")
    if cookie:
        print(f"[Cookie] 已加载，长度：{len(cookie)}", flush=True)
    else:
        print(f"[Cookie] 未配置或为空", flush=True)
    return cookie


def check_should_analyze(user_message: str) -> bool:
    """使用 LLM 判断用户是否要求分析数据"""
    system_prompt = SystemMessage(content="""你是一个意图识别助手。
判断用户是否要求对微博数据进行分析。

只返回 true 或 false，不要返回其他内容。

用户要求分析的典型场景：
- 明确说"分析"、"生成报告"、"统计"、"总结"等
- 说"搜索并分析"、"爬取后分析"等组合请求

示例：
"帮我搜索迪丽热巴的微博" → false
"搜索伊朗局势的微博" → false
"帮我搜索并分析" → true
"搜索迪丽热巴的微博并分析" → true
"生成分析报告" → true
"统计一下数据" → true
""")

    response = llm.invoke([
        system_prompt,
        HumanMessage(content=f"请判断用户是否要求分析数据：{user_message}")
    ])

    result = response.content.strip().lower()
    return result in ["true", "是", "yes"]


async def crawler_node(state: dict) -> dict:
    """搜索节点：调用微博搜索工具"""
    messages = state.get("messages", [])

    user_message = ""
    for msg in messages:
        if isinstance(msg, HumanMessage):
            user_message = msg.content if hasattr(msg, 'content') else str(msg)
            break

    if not user_message:
        return {"messages": [AIMessage(content="未收到用户消息，请重新输入")]}

    # 判断用户是否要求分析
    should_analyze = check_should_analyze(user_message)

    keyword = extract_keyword(user_message)
    weibo_type = extract_weibo_type(user_message)
    contain_type = extract_contain_type(user_message)

    weibo_type_names = {
        0: "全部微博", 1: "原创微博", 2: "热门微博",
        3: "关注人微博", 4: "认证用户微博", 5: "媒体微博", 6: "观点微博"
    }
    contain_type_names = {
        0: "不筛选", 1: "包含图片", 2: "包含视频", 3: "包含音乐", 4: "包含短链接"
    }

    time_range = extract_time_range(user_message)
    end_date = datetime.now().strftime("%Y-%m-%d")
    start_date = (datetime.now() - timedelta(days=time_range)).strftime("%Y-%m-%d")

    # HITL 确认
    hitl_manager = get_hitl_manager()
    if hitl_manager._mode != HITLMode.AUTO:
        tool_params = {
            "keyword": keyword,
            "weibo_type": weibo_type_names.get(weibo_type, "全部微博"),
            "contain_type": contain_type_names.get(contain_type, "不筛选"),
            "time_range": f"{start_date} 至 {end_date}（{time_range} 天）"
        }
        should_execute, final_params = confirm_tool_call("weibo_search", tool_params)
        if not should_execute:
            return {
                "messages": [AIMessage(content="已取消搜索任务。")],
                "next_node": "end"
            }
        # 如果用户修改了参数，更新
        if final_params.get("keyword"):
            keyword = final_params["keyword"]

    print("\n" + "=" * 50, flush=True)
    print(f"[Search] 正在搜索关键词：{keyword}", flush=True)
    print(f"[Search] 微博类型：{weibo_type_names.get(weibo_type, '全部微博')}", flush=True)
    print(f"[Search] 内容筛选：{contain_type_names.get(contain_type, '不筛选')}", flush=True)
    print(f"[Search] 时间范围：{start_date} 至 {end_date}（{time_range} 天）", flush=True)
    print("=" * 50, flush=True)

    try:
        cookie = get_cookie()
        if not cookie:
            return {"messages": [AIMessage(content="Cookie 未配置，请先在 .env 文件中设置 WEIBO_COOKIE")]}

        base_dir = r"c:\Users\Chuan\Desktop\Agent 项目\src\data"
        output_dir = os.path.join(base_dir, keyword)
        os.makedirs(output_dir, exist_ok=True)

        config = SearchConfig(
            keywords=[keyword],
            start_date=start_date,
            end_date=end_date,
            cookie=cookie,
            weibo_type=weibo_type,
            contain_type=contain_type,
            limit_result=0,
            download_delay=2.0,
            output_dir=output_dir,
        )

        results = await asyncio.to_thread(run_search, config)

        print("\n" + "=" * 50, flush=True)
        print(f"[Search] 搜索任务完成，获取 {len(results)} 条微博", flush=True)
        print("=" * 50, flush=True)

        if not results:
            return {
                "messages": [AIMessage(content=f"未获取到关键词 '{keyword}' 的微博数据，请尝试其他关键词")],
                "raw_documents": [],
                "next_node": "end"
            }

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        csv_filename = f"weibo_{timestamp}.csv"
        csv_path = os.path.join(output_dir, csv_filename)
        save_to_csv(results, csv_path)

        result_json = json.dumps(results, ensure_ascii=False, indent=2)
        
        memory = get_long_term_memory()
        memory.add_search_history(
            user_id=DEFAULT_USER_ID,
            keyword=keyword,
            weibo_type=weibo_type,
            contain_type=contain_type,
            time_range=time_range,
            result_count=len(results),
            csv_path=csv_path
        )
        print(f"[Memory] 已记录搜索历史：{keyword}", flush=True)

        # 如果用户要求分析，继续执行分析节点
        if should_analyze:
            return {
                "messages": [AIMessage(content=f"成功搜索 {len(results)} 条微博，正在分析数据...")],
                "raw_documents": [result_json],
                "keyword": keyword,
                "csv_path": csv_path,
                "output_dir": output_dir,
                "next_node": "analyzer"
            }
        else:
            return {
                "messages": [AIMessage(content=f"✅ 成功搜索 {len(results)} 条微博\n\n数据已保存到：`{csv_path}`\n\n如需分析报告，请告诉我'分析一下数据'或'生成报告'。")],
                "raw_documents": [result_json],
                "keyword": keyword,
                "csv_path": csv_path,
                "output_dir": output_dir,
                "next_node": "end"
            }

    except Exception as e:
        error_msg = str(e)
        print("\n" + "=" * 50, flush=True)
        print(f"[Search] 错误：{error_msg}", flush=True)
        print("=" * 50, flush=True)

        return {"messages": [AIMessage(content=f"搜索任务失败：{error_msg}")], "next_node": "end"}


async def analyzer_node(state: dict) -> dict:
    """分析节点：调用分析工具生成详细报告"""
    csv_path = state.get("csv_path", "")
    keyword = state.get("keyword", "")
    output_dir = state.get("output_dir", "")

    if not csv_path:
        data_dir = r"c:\Users\Chuan\Desktop\Agent 项目\src\data"

        # 找最新的 CSV 文件（按创建时间排序）
        latest_csv = None
        latest_time = 0
        latest_folder = None
        latest_keyword = None

        for folder in os.listdir(data_dir):
            folder_path = os.path.join(data_dir, folder)
            if os.path.isdir(folder_path):
                for file in os.listdir(folder_path):
                    if file.endswith('.csv'):
                        file_path = os.path.join(folder_path, file)
                        ctime = os.path.getctime(file_path)
                        if ctime > latest_time:
                            latest_time = ctime
                            latest_csv = file_path
                            latest_folder = folder_path
                            latest_keyword = folder

        if latest_csv:
            csv_path = latest_csv
            output_dir = latest_folder
            keyword = latest_keyword
            print(f"\n[Analyzer] 找到最新 CSV: {csv_path} (关键词：{keyword})", flush=True)
        else:
            print("\n" + "=" * 50, flush=True)
            print("[Analyzer] 未找到 CSV 数据文件", flush=True)
            print("=" * 50, flush=True)
            return {
                "messages": [
                    AIMessage(content="未找到可分析的 CSV 数据文件。请先执行搜索任务，例如：`帮我搜索迪丽热巴的微博`")
                ]
            }

    # 告诉用户正在分析哪个文件
    print("\n" + "=" * 50, flush=True)
    print(f"[Analyzer] 正在分析数据：{csv_path}", flush=True)
    print(f"[Analyzer] 关键词：{keyword}", flush=True)
    print("=" * 50, flush=True)

    try:
        result = await asyncio.to_thread(analyze_weibo_data, csv_path, output_dir, keyword)
        
        stats = result.get('基础统计', {})
        
        summary = f"""📊 **分析完成！**

**基础统计**：
- 总微博数：{stats.get('总微博数', 0)} 条
- 总互动数：{stats.get('总互动数', 0)} 次
- 平均互动数：{stats.get('平均互动数', 0)} 次
- 最高互动数：{stats.get('最大互动数', 0)} 次

**报告文件**：
- Markdown 报告：analysis_report_*.md
- HTML 交互报告：analysis_report_*.html
- 分析数据：analysis_data_*.json

请在 `{output_dir}` 目录下查看详细报告。
"""
        
        memory = get_long_term_memory()
        memory.add_analysis_history(
            user_id=DEFAULT_USER_ID,
            keyword=keyword,
            csv_path=csv_path,
            report_path=output_dir,
            summary=summary
        )
        print(f"[Memory] 已记录分析历史：{keyword}", flush=True)
        
        print("\n" + "=" * 50, flush=True)
        print("[Analyzer] 分析任务完成", flush=True)
        print("=" * 50, flush=True)

        return {"messages": [AIMessage(content=summary)]}

    except Exception as e:
        error_msg = str(e)
        print("\n" + "=" * 50, flush=True)
        print(f"[Analyzer] 错误：{error_msg}", flush=True)
        print("=" * 50, flush=True)
        import traceback
        traceback.print_exc()

        return {"messages": [AIMessage(content=f"分析任务失败：{error_msg}")]}


def memory_node(state: dict) -> dict:
    """记忆节点"""
    print("\n" + "=" * 50, flush=True)
    print("[Memory] 记忆操作已完成", flush=True)
    print("=" * 50, flush=True)
    return state


def router_node(state: dict) -> dict:
    """路由节点：使用 LLM 分析用户意图，决定调用哪个工具"""
    messages = state.get("messages", [])

    user_message = ""
    for msg in messages:
        if isinstance(msg, HumanMessage):
            user_message = msg.content if hasattr(msg, 'content') else str(msg)
            break

    if not user_message:
        return {"next_node": "chat"}

    system_prompt = SystemMessage(content="""你是一个意图识别助手。
分析用户的微博相关请求，判断需要调用哪个工具节点。

可用的节点：
- crawler: 搜索微博数据（当用户请求搜索、爬取、搜集、获取微博内容时）
- analyzer: 分析已有的微博数据（当用户请求分析、统计、总结已有数据时）
- chat: 普通聊天对话（当用户只是打招呼、提问、或请求与微博数据无关的内容时）

规则：
1. 只返回节点名称：crawler、analyzer 或 chat
2. 不要返回任何解释或其他内容

示例：
用户："帮我搜索迪丽热巴的微博" → crawler
用户："搜集伊朗局势的微博" → crawler
用户："分析一下数据" → analyzer
用户："给我分析报告" → analyzer
用户："你好" → chat
用户："你是谁" → chat
""")

    response = llm.invoke([
        system_prompt,
        HumanMessage(content=f"请分析用户意图并返回节点名称：{user_message}")
    ])

    next_node = response.content.strip().lower()
    next_node = next_node.replace('"', '').replace("'", '').replace("节点：", "").strip()

    if next_node not in ["crawler", "analyzer", "chat"]:
        next_node = "chat"

    print("\n" + "=" * 50, flush=True)
    print(f"[Router] 用户消息：{user_message}", flush=True)
    print(f"[Router] 识别意图 → 节点：{next_node}", flush=True)
    print("=" * 50, flush=True)

    return {"next_node": next_node}


def extract_user_info(user_message: str) -> dict:
    """从用户消息中提取个人信息"""
    import re
    
    info = {}
    
    name_patterns = [
        r"我叫([^\s，。！？,\.]+)",
        r"我的名字是([^\s，。！？,\.]+)",
        r"我是([^\s，。！？,\.]+)",
    ]
    
    for pattern in name_patterns:
        match = re.search(pattern, user_message)
        if match:
            name = match.group(1).strip()
            if len(name) <= 10 and name not in ["一个", "那个", "这个", "你的", "我的"]:
                info["nickname"] = name
                break
    
    return info


async def chat_node(state: dict) -> dict:
    """聊天节点：处理普通对话"""
    messages = state.get("messages", [])
    memory = get_long_term_memory()
    
    user_preferences = memory.get_all_preferences(DEFAULT_USER_ID)
    user_profile = memory.get_user_profile(DEFAULT_USER_ID)
    recent_searches = memory.get_search_history(DEFAULT_USER_ID, limit=5)
    
    user_info_context = ""
    if user_profile and user_profile.get("nickname"):
        user_info_context += f"\n用户昵称：{user_profile['nickname']}"
    if user_preferences:
        user_info_context += f"\n用户偏好：{json.dumps(user_preferences, ensure_ascii=False)}"
    if recent_searches:
        keywords = [s['keyword'] for s in recent_searches if s.get('keyword')]
        if keywords:
            user_info_context += f"\n用户最近搜索过：{', '.join(keywords[:3])}"

    system_prompt = SystemMessage(content=f"""你是一个友好的微博助手。
你可以和用户聊天，解答关于微博使用的问题。
如果用户需要搜索或分析微博数据，可以引导用户使用相应的功能。

{user_info_context}

如果用户告诉你他们的名字或偏好，请记住并在后续对话中使用。
""")

    response = await llm.ainvoke([system_prompt] + messages)
    
    user_message = ""
    for msg in messages:
        if isinstance(msg, HumanMessage):
            user_message = msg.content if hasattr(msg, 'content') else str(msg)
            break
    
    if user_message:
        extracted_info = extract_user_info(user_message)
        if extracted_info:
            for key, value in extracted_info.items():
                memory.set_preference(DEFAULT_USER_ID, key, value)
                print(f"[Memory] 已记录用户信息：{key} = {value}", flush=True)
        
        memory.add_conversation(DEFAULT_USER_ID, "user", user_message)
        memory.add_conversation(DEFAULT_USER_ID, "assistant", response.content)

    return {"messages": [AIMessage(content=response.content)]}
