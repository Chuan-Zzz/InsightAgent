# -*- coding: utf-8 -*-
"""
长期记忆模块 - 基于 SQLite 存储个人信息和偏好
"""
import sqlite3
import json
from datetime import datetime
from typing import Optional, List, Dict, Any
from pathlib import Path


class LongTermMemory:
    """长期记忆管理类 - 使用 SQLite 持久化存储"""

    def __init__(self, db_path: str = "long_term_memory.db"):
        """
        初始化长期记忆

        Args:
            db_path: SQLite 数据库文件路径
        """
        self.db_path = db_path
        self.conn = None
        self._connect()
        self._init_tables()

    def _connect(self):
        """建立数据库连接"""
        # 确保目录存在
        db_file = Path(self.db_path)
        db_file.parent.mkdir(parents=True, exist_ok=True)

        self.conn = sqlite3.connect(
            str(db_file),
            check_same_thread=False,
            detect_types=sqlite3.PARSE_DECLTYPES
        )
        self.conn.row_factory = sqlite3.Row

    def _init_tables(self):
        """初始化数据表"""
        cursor = self.conn.cursor()

        # 用户信息表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS user_profiles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT UNIQUE NOT NULL,
                nickname TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 用户偏好表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS user_preferences (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                pref_key TEXT NOT NULL,
                pref_value TEXT NOT NULL,
                pref_type TEXT DEFAULT 'string',
                description TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, pref_key)
            )
        """)

        # 搜索历史表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS search_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT,
                keyword TEXT NOT NULL,
                weibo_type INTEGER DEFAULT 0,
                contain_type INTEGER DEFAULT 0,
                time_range INTEGER DEFAULT 7,
                result_count INTEGER DEFAULT 0,
                csv_path TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 分析历史表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS analysis_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT,
                keyword TEXT NOT NULL,
                csv_path TEXT NOT NULL,
                report_path TEXT,
                summary TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 对话历史表（简化版，只存储关键信息）
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS conversation_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                session_id TEXT,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 创建索引
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_preferences_user
            ON user_preferences(user_id)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_search_history_user
            ON search_history(user_id)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_analysis_history_user
            ON analysis_history(user_id)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_conversation_history_user
            ON conversation_history(user_id)
        """)

        self.conn.commit()

    # ==================== 用户信息管理 ====================

    def create_or_update_user(self, user_id: str, nickname: Optional[str] = None) -> bool:
        """创建或更新用户信息"""
        try:
            cursor = self.conn.cursor()
            cursor.execute("""
                INSERT INTO user_profiles (user_id, nickname)
                VALUES (?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    nickname = excluded.nickname,
                    updated_at = CURRENT_TIMESTAMP
            """, (user_id, nickname))
            self.conn.commit()
            return True
        except Exception as e:
            print(f"[LongTermMemory] 创建/更新用户失败：{e}")
            return False

    def get_user_profile(self, user_id: str) -> Optional[Dict]:
        """获取用户信息"""
        cursor = self.conn.cursor()
        cursor.execute(
            "SELECT * FROM user_profiles WHERE user_id = ?",
            (user_id,)
        )
        row = cursor.fetchone()
        if row:
            return dict(row)
        return None

    # ==================== 用户偏好管理 ====================

    def set_preference(self, user_id: str, key: str, value: Any,
                       description: str = "", pref_type: Optional[str] = None) -> bool:
        """
        设置用户偏好

        Args:
            user_id: 用户 ID
            key: 偏好键
            value: 偏好值（自动转换为 JSON 字符串）
            description: 偏好描述
            pref_type: 数据类型（string/int/float/bool/json）
        """
        try:
            # 自动推断类型
            if pref_type is None:
                if isinstance(value, bool):
                    pref_type = "bool"
                elif isinstance(value, int):
                    pref_type = "int"
                elif isinstance(value, float):
                    pref_type = "float"
                elif isinstance(value, (dict, list)):
                    pref_type = "json"
                else:
                    pref_type = "string"

            # 值转换
            if pref_type == "json":
                value_str = json.dumps(value, ensure_ascii=False)
            else:
                value_str = str(value)

            cursor = self.conn.cursor()
            cursor.execute("""
                INSERT INTO user_preferences (user_id, pref_key, pref_value, pref_type, description)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(user_id, pref_key) DO UPDATE SET
                    pref_value = excluded.pref_value,
                    pref_type = excluded.pref_type,
                    description = excluded.description,
                    updated_at = CURRENT_TIMESTAMP
            """, (user_id, key, value_str, pref_type, description))
            self.conn.commit()
            return True
        except Exception as e:
            print(f"[LongTermMemory] 设置偏好失败：{e}")
            return False

    def get_preference(self, user_id: str, key: str,
                       default: Any = None) -> Any:
        """获取用户偏好"""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT pref_value, pref_type FROM user_preferences
            WHERE user_id = ? AND pref_key = ?
        """, (user_id, key))
        row = cursor.fetchone()

        if not row:
            return default

        value_str, pref_type = row['pref_value'], row['pref_type']

        # 类型转换
        try:
            if pref_type == "int":
                return int(value_str)
            elif pref_type == "float":
                return float(value_str)
            elif pref_type == "bool":
                return value_str.lower() in ("true", "1", "yes")
            elif pref_type == "json":
                return json.loads(value_str)
            else:
                return value_str
        except Exception:
            return default

    def get_all_preferences(self, user_id: str) -> Dict[str, Any]:
        """获取用户所有偏好"""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT pref_key, pref_value, pref_type FROM user_preferences
            WHERE user_id = ?
        """, (user_id,))

        preferences = {}
        for row in cursor.fetchall():
            key = row['pref_key']
            value_str = row['pref_value']
            pref_type = row['pref_type']

            try:
                if pref_type == "int":
                    preferences[key] = int(value_str)
                elif pref_type == "float":
                    preferences[key] = float(value_str)
                elif pref_type == "bool":
                    preferences[key] = value_str.lower() in ("true", "1", "yes")
                elif pref_type == "json":
                    preferences[key] = json.loads(value_str)
                else:
                    preferences[key] = value_str
            except Exception:
                preferences[key] = value_str

        return preferences

    def delete_preference(self, user_id: str, key: str) -> bool:
        """删除用户偏好"""
        try:
            cursor = self.conn.cursor()
            cursor.execute("""
                DELETE FROM user_preferences
                WHERE user_id = ? AND pref_key = ?
            """, (user_id, key))
            self.conn.commit()
            return True
        except Exception as e:
            print(f"[LongTermMemory] 删除偏好失败：{e}")
            return False

    # ==================== 搜索历史管理 ====================

    def add_search_history(self, user_id: str, keyword: str,
                           weibo_type: int = 0, contain_type: int = 0,
                           time_range: int = 7, result_count: int = 0,
                           csv_path: str = "") -> bool:
        """添加搜索历史记录"""
        try:
            cursor = self.conn.cursor()
            cursor.execute("""
                INSERT INTO search_history
                (user_id, keyword, weibo_type, contain_type, time_range, result_count, csv_path)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (user_id, keyword, weibo_type, contain_type, time_range, result_count, csv_path))
            self.conn.commit()
            return True
        except Exception as e:
            print(f"[LongTermMemory] 添加搜索历史失败：{e}")
            return False

    def get_search_history(self, user_id: str,
                           limit: int = 20) -> List[Dict]:
        """获取搜索历史记录"""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT * FROM search_history
            WHERE user_id = ?
            ORDER BY created_at DESC
            LIMIT ?
        """, (user_id, limit))

        return [dict(row) for row in cursor.fetchall()]

    def get_frequent_keywords(self, user_id: str,
                              limit: int = 10) -> List[Dict]:
        """获取用户常用关键词"""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT keyword, COUNT(*) as search_count,
                   MAX(created_at) as last_searched
            FROM search_history
            WHERE user_id = ?
            GROUP BY keyword
            ORDER BY search_count DESC, last_searched DESC
            LIMIT ?
        """, (user_id, limit))

        return [dict(row) for row in cursor.fetchall()]

    # ==================== 分析历史管理 ====================

    def add_analysis_history(self, user_id: str, keyword: str,
                             csv_path: str, report_path: str = "",
                             summary: str = "") -> bool:
        """添加分析历史记录"""
        try:
            cursor = self.conn.cursor()
            cursor.execute("""
                INSERT INTO analysis_history
                (user_id, keyword, csv_path, report_path, summary)
                VALUES (?, ?, ?, ?, ?)
            """, (user_id, keyword, csv_path, report_path, summary))
            self.conn.commit()
            return True
        except Exception as e:
            print(f"[LongTermMemory] 添加分析历史失败：{e}")
            return False

    def get_analysis_history(self, user_id: str,
                             limit: int = 20) -> List[Dict]:
        """获取分析历史记录"""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT * FROM analysis_history
            WHERE user_id = ?
            ORDER BY created_at DESC
            LIMIT ?
        """, (user_id, limit))

        return [dict(row) for row in cursor.fetchall()]

    # ==================== 对话历史管理 ====================

    def add_conversation(self, user_id: str, role: str, content: str,
                         session_id: Optional[str] = None) -> bool:
        """
        添加对话记录

        Args:
            user_id: 用户 ID
            role: 角色（user/assistant）
            content: 对话内容
            session_id: 会话 ID（可选）
        """
        try:
            cursor = self.conn.cursor()
            cursor.execute("""
                INSERT INTO conversation_history
                (user_id, session_id, role, content)
                VALUES (?, ?, ?, ?)
            """, (user_id, session_id, role, content))
            self.conn.commit()
            return True
        except Exception as e:
            print(f"[LongTermMemory] 添加对话失败：{e}")
            return False

    def get_conversation_history(self, user_id: str,
                                 session_id: Optional[str] = None,
                                 limit: int = 50) -> List[Dict]:
        """获取对话历史记录"""
        cursor = self.conn.cursor()

        if session_id:
            cursor.execute("""
                SELECT * FROM conversation_history
                WHERE user_id = ? AND session_id = ?
                ORDER BY created_at DESC
                LIMIT ?
            """, (user_id, session_id, limit))
        else:
            cursor.execute("""
                SELECT * FROM conversation_history
                WHERE user_id = ?
                ORDER BY created_at DESC
                LIMIT ?
            """, (user_id, limit))

        rows = cursor.fetchall()
        return [dict(row) for row in reversed(rows)]  # 按时间正序返回

    def clear_conversation_history(self, user_id: str,
                                    session_id: Optional[str] = None) -> bool:
        """清除对话历史"""
        try:
            cursor = self.conn.cursor()
            if session_id:
                cursor.execute("""
                    DELETE FROM conversation_history
                    WHERE user_id = ? AND session_id = ?
                """, (user_id, session_id))
            else:
                cursor.execute("""
                    DELETE FROM conversation_history
                    WHERE user_id = ?
                """, (user_id,))
            self.conn.commit()
            return True
        except Exception as e:
            print(f"[LongTermMemory] 清除对话历史失败：{e}")
            return False

    # ==================== 工具方法 ====================

    def close(self):
        """关闭数据库连接"""
        if self.conn:
            self.conn.close()
            self.conn = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()


# 全局实例（单例模式）
_long_term_memory: Optional[LongTermMemory] = None


def get_long_term_memory(db_path: str = None) -> LongTermMemory:
    """
    获取长期记忆实例（单例）

    Args:
        db_path: 数据库路径（可选，首次调用时设置）

    Returns:
        LongTermMemory 实例
    """
    global _long_term_memory

    if _long_term_memory is None:
        if db_path:
            _long_term_memory = LongTermMemory(db_path)
        else:
            _long_term_memory = LongTermMemory()

    return _long_term_memory


def init_long_term_memory(db_path: str) -> LongTermMemory:
    """
    初始化长期记忆实例

    Args:
        db_path: 数据库路径

    Returns:
        LongTermMemory 实例
    """
    global _long_term_memory
    _long_term_memory = LongTermMemory(db_path)
    return _long_term_memory
