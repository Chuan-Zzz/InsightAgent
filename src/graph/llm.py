# -*- coding: utf-8 -*-
"""
LLM 配置模块
"""
import os
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

load_dotenv()

llm = ChatOpenAI(
    api_key=os.getenv("api_key"),
    model="qwen3.5-plus",
    base_url=os.getenv("base_url"),
)
