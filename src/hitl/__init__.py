# -*- coding: utf-8 -*-
"""
Human in the Loop (HITL) 模块 - 工具调用前的人工确认

支持三种模式：
1. 命令行模式 (CLI) - 使用 input() 阻塞等待
2. 前端模式 (Frontend) - 使用状态轮询
3. 自动模式 (Auto) - 自动确认跳过

示例:
    # 命令行模式
    should_execute, params = confirm_tool_call("weibo_search", {"keywords": ["测试"]})

    # 前端模式
    request_id = create_hitl_request("session1", "weibo_search", {...})
    # 前端显示确认对话框
    result = manager.wait_for_response(request_id)
"""
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from enum import Enum
import json
import os
import threading
import time
import uuid

from dotenv import load_dotenv
load_dotenv()


class ToolAction(Enum):
    """工具操作类型"""
    EXECUTE = "execute"      # 执行工具
    SKIP = "skip"           # 跳过此工具
    MODIFY = "modify"       # 修改参数后执行
    ABORT = "abort"         # 中止整个流程
    WAITING = "waiting"     # 等待用户确认


class HITLMode(Enum):
    """HITL 运行模式"""
    CLI = "cli"             # 命令行模式
    FRONTEND = "frontend"   # 前端模式
    AUTO = "auto"           # 自动确认模式


@dataclass
class ToolConfirmation:
    """工具确认信息"""
    tool_name: str
    tool_description: str
    parameters: Dict[str, Any]
    action: ToolAction = ToolAction.WAITING
    modified_params: Optional[Dict] = None
    reason: str = ""


@dataclass
class HITLRequest:
    """HITL 请求（用于前端模式）"""
    request_id: str
    tool_name: str
    tool_description: str
    parameters: Dict[str, Any]
    status: ToolAction = ToolAction.WAITING
    modified_params: Optional[Dict] = None
    reason: str = ""
    created_at: float = field(default_factory=time.time)
    responded_at: Optional[float] = None


class HITLManager:
    """
    Human in the Loop 管理器

    统一管理三种模式的 HITL 功能
    """

    def __init__(self, mode: Optional[HITLMode] = None, timeout: int = 300):
        """
        初始化 HITL 管理器

        Args:
            mode: 运行模式，None 表示从环境变量读取
            timeout: 超时时间（秒）
        """
        self._mode = mode or self._detect_mode()
        self._timeout = timeout
        self._tool_registry: Dict[str, Dict] = {}
        self._requests: Dict[str, HITLRequest] = {}
        self._session_requests: Dict[str, List[str]] = {}
        self._lock = threading.Lock()

        # 注册默认工具
        self._register_default_tools()

    def _detect_mode(self) -> HITLMode:
        """从环境变量检测运行模式"""
        mode_str = os.getenv("HITL_AUTO_CONFIRM", "false").lower()
        if mode_str == "true":
            return HITLMode.AUTO
        elif mode_str == "frontend":
            return HITLMode.FRONTEND
        return HITLMode.CLI

    def _register_default_tools(self):
        """注册默认工具"""
        self.register_tool(
            "weibo_search",
            "微博搜索工具 - 根据关键词搜索微博数据"
        )
        self.register_tool(
            "weibo_analyzer",
            "微博数据分析工具 - 对微博数据进行分析并生成报告"
        )

    def register_tool(self, name: str, description: str):
        """注册工具"""
        self._tool_registry[name] = {"description": description}

    def confirm(
        self,
        tool_name: str,
        parameters: Dict[str, Any],
        session_id: Optional[str] = None
    ) -> Tuple[bool, Dict[str, Any]]:
        """
        工具调用前确认

        Args:
            tool_name: 工具名称
            parameters: 工具参数
            session_id: 会话 ID（前端模式必需）

        Returns:
            (是否执行，最终参数)
        """
        tool_info = self._tool_registry.get(tool_name, {})
        tool_description = tool_info.get("description", f"调用工具：{tool_name}")

        if self._mode == HITLMode.AUTO:
            return True, parameters

        elif self._mode == HITLMode.CLI:
            return self._cli_confirm(tool_name, tool_description, parameters)

        elif self._mode == HITLMode.FRONTEND:
            if not session_id:
                raise ValueError("前端模式需要 session_id")
            return self._frontend_confirm(tool_name, tool_description, parameters, session_id)

        return True, parameters

    def _cli_confirm(
        self,
        tool_name: str,
        tool_description: str,
        parameters: Dict[str, Any]
    ) -> Tuple[bool, Dict[str, Any]]:
        """命令行确认"""
        print("\n" + "=" * 60)
        print("[HITL] 工具调用确认")
        print("=" * 60)
        print(f"工具名称：{tool_name}")
        print(f"工具描述：{tool_description}")
        print("工具参数:")
        for key, value in parameters.items():
            print(f"  - {key}: {value}")
        print("=" * 60)
        print("请选择操作：")
        print("  [Y] 执行工具")
        print("  [N] 跳过此工具")
        print("  [M] 修改参数后执行")
        print("  [A] 中止整个流程")
        print("=" * 60)

        while True:
            choice = input("请输入您的选择 (Y/N/M/A): ").strip().lower()
            if choice == "y" or choice == "":
                return True, parameters
            elif choice == "n":
                return False, parameters
            elif choice == "m":
                print("\n请输入要修改的参数（JSON 格式）：")
                modify_input = input("> ").strip()
                if modify_input:
                    try:
                        modified = json.loads(modify_input)
                        return True, {**parameters, **modified}
                    except json.JSONDecodeError as e:
                        print(f"JSON 格式错误：{e}，请重新输入")
                        continue
                return True, parameters
            elif choice == "a":
                return False, parameters
            else:
                print("无效的选择，请重新输入")

    def _frontend_confirm(
        self,
        tool_name: str,
        tool_description: str,
        parameters: Dict[str, Any],
        session_id: str
    ) -> Tuple[bool, Dict[str, Any]]:
        """前端确认（创建请求并等待响应）"""
        request_id = str(uuid.uuid4())

        with self._lock:
            request = HITLRequest(
                request_id=request_id,
                tool_name=tool_name,
                tool_description=tool_description,
                parameters=parameters
            )
            self._requests[request_id] = request
            if session_id not in self._session_requests:
                self._session_requests[session_id] = []
            self._session_requests[session_id].append(request_id)

        # 轮询等待响应
        result = self._wait_for_response(request_id)

        if not result or result["status"] == ToolAction.WAITING:
            return False, parameters

        should_execute = result["status"] in (ToolAction.EXECUTE, ToolAction.MODIFY)
        final_params = result.get("modified_params") or parameters

        return should_execute, final_params

    def _wait_for_response(
        self,
        request_id: str,
        poll_interval: float = 1.0
    ) -> Optional[Dict]:
        """轮询等待用户响应"""
        start_time = time.time()

        while True:
            with self._lock:
                request = self._requests.get(request_id)
                if request and request.status != ToolAction.WAITING:
                    return {
                        "status": request.status,
                        "modified_params": request.modified_params,
                        "reason": request.reason
                    }

            if time.time() - start_time > self._timeout:
                return None

            time.sleep(poll_interval)

    def respond(
        self,
        request_id: str,
        choice: str,
        modified_params: Optional[Dict] = None,
        reason: str = ""
    ) -> bool:
        """响应用户确认（前端模式）"""
        with self._lock:
            request = self._requests.get(request_id)
            if not request:
                return False

            request.status = {
                "execute": ToolAction.EXECUTE,
                "skip": ToolAction.SKIP,
                "modify": ToolAction.MODIFY,
                "abort": ToolAction.ABORT
            }.get(choice.lower(), ToolAction.WAITING)

            request.modified_params = modified_params
            request.reason = reason
            request.responded_at = time.time()

            return True

    def get_pending_requests(self, session_id: str) -> List[HITLRequest]:
        """获取待确认的请求列表（前端模式）"""
        with self._lock:
            request_ids = self._session_requests.get(session_id, [])
            pending = []
            for rid in request_ids:
                req = self._requests.get(rid)
                if req and req.status == ToolAction.WAITING:
                    if time.time() - req.created_at <= self._timeout:
                        pending.append(req)
                    else:
                        req.status = ToolAction.ABORT  # 超时
            return pending

    def clear_session(self, session_id: str):
        """清除会话数据"""
        with self._lock:
            request_ids = self._session_requests.pop(session_id, [])
            for rid in request_ids:
                self._requests.pop(rid, None)


# 全局单例
_hitl_manager: Optional[HITLManager] = None


def get_hitl_manager() -> HITLManager:
    """获取 HITL 管理器（单例）"""
    global _hitl_manager
    if _hitl_manager is None:
        _hitl_manager = HITLManager()
    return _hitl_manager


def confirm_tool_call(
    tool_name: str,
    parameters: Dict[str, Any],
    session_id: Optional[str] = None
) -> Tuple[bool, Dict[str, Any]]:
    """
    便捷函数：工具调用前确认

    Args:
        tool_name: 工具名称
        parameters: 工具参数
        session_id: 会话 ID（前端模式必需）

    Returns:
        (should_execute, final_parameters)
    """
    manager = get_hitl_manager()
    return manager.confirm(tool_name, parameters, session_id)


def create_hitl_request(
    session_id: str,
    tool_name: str,
    tool_description: str,
    parameters: Dict[str, Any]
) -> str:
    """
    便捷函数：创建 HITL 请求（前端模式）

    Returns:
        request_id
    """
    manager = get_hitl_manager()
    tool_info = manager._tool_registry.get(tool_name, {})
    desc = tool_info.get("description", tool_description)

    request_id = str(uuid.uuid4())
    with manager._lock:
        request = HITLRequest(
            request_id=request_id,
            tool_name=tool_name,
            tool_description=desc,
            parameters=parameters
        )
        manager._requests[request_id] = request
        if session_id not in manager._session_requests:
            manager._session_requests[session_id] = []
        manager._session_requests[session_id].append(request_id)

    return request_id


def respond_to_hitl(
    request_id: str,
    choice: str,
    modified_params: Optional[Dict] = None,
    reason: str = ""
) -> bool:
    """
    便捷函数：响应用户确认（前端模式）

    Args:
        request_id: 请求 ID
        choice: execute/skip/modify/abort
        modified_params: 修改的参数
        reason: 原因说明
    """
    manager = get_hitl_manager()
    return manager.respond(request_id, choice, modified_params, reason)
