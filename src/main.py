# -*- coding: utf-8 -*-
"""
微博爬虫分析 Agent - 主入口
"""
import asyncio
import os
import sys

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from dotenv import load_dotenv
load_dotenv()

from src.graph.graph import run_agent_stream


async def main():
    """主函数"""
    print("=" * 50)
    print("微博爬虫分析 Agent")
    print("=" * 50)
    print()
    print("欢迎使用微博爬虫分析 Agent！")
    print("您可以输入以下类型的指令：")
    print("  - 爬取 [关键词] 的微博")
    print("  - 搜索 [关键词] 相关微博")
    print("  - 分析微博数据")
    print("  - 退出 (quit/exit)")
    print()

    while True:
        try:
            user_input = input("请输入指令：").strip()

            if not user_input:
                continue

            if user_input.lower() in ["quit", "exit", "q"]:
                print("再见！")
                break

            print()

            async for event in run_agent_stream(user_input):
                event_type = event.get("event", "")
                
                if event_type == "on_chain_start":
                    name = event.get("name", "")
                    if name in ["crawler", "analyzer", "chat", "router"]:
                        print(f"\n▶ 开始执行：{name}", flush=True)
                
                elif event_type == "on_chain_end":
                    name = event.get("name", "")
                    if name in ["crawler", "analyzer", "chat", "router"]:
                        print(f"✓ 完成执行：{name}", flush=True)
                
                elif event_type == "on_chat_model_stream":
                    data = event.get("data", {})
                    chunk = data.get("chunk")
                    if chunk and hasattr(chunk, "content"):
                        content = chunk.content
                        if content:
                            print(content, end="", flush=True)
                
                elif event_type == "on_tool_start":
                    name = event.get("name", "")
                    print(f"\n🔧 调用工具：{name}", flush=True)
                
                elif event_type == "on_tool_end":
                    name = event.get("name", "")
                    print(f"✓ 工具完成：{name}", flush=True)

            print("\n")

        except KeyboardInterrupt:
            print("\n\n中断退出")
            break
        except Exception as e:
            print(f"\n错误：{e}\n")


if __name__ == "__main__":
    asyncio.run(main())
