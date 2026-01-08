import sqlite3
import uuid
import os
from contextlib import contextmanager
from datetime import datetime
from core.settings import settings

class ChatHistoryStorage:
    """
    管理对话会话列表的元数据 (Thread Metadata)。
    注意：具体的对话内容(Message)由 LangGraph 的 Checkpointer 管理，
    这里只管理 '会话列表'、'重命名'、'删除' 等外层逻辑。
    """
    
    def __init__(self):
        self.db_path = settings.DB_CHECKPOINTS_PATH
        self._init_metadata_table()

    @contextmanager
    def _get_conn(self):
        # check_same_thread=False 允许在 Streamlit 多线程环境中使用
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        try:
            yield conn
        finally:
            conn.close()

    def _init_metadata_table(self):
        with self._get_conn() as conn:
            # 创建会话元数据表
            conn.execute('''
                CREATE TABLE IF NOT EXISTS thread_metadata (
                    thread_id TEXT PRIMARY KEY,
                    name TEXT,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            # 兼容旧数据：如果 checkpoints 表存在但 metadata 没数据，尝试迁移
            try:
                cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='checkpoints'")
                if cursor.fetchone():
                    conn.execute('''
                        INSERT OR IGNORE INTO thread_metadata (thread_id, name)
                        SELECT DISTINCT thread_id, '未命名会话' FROM checkpoints
                    ''')
            except Exception:
                pass
            conn.commit()

    def get_all_threads(self):
        """获取所有会话列表，按时间倒序"""
        with self._get_conn() as conn:
            cursor = conn.execute("SELECT thread_id, name FROM thread_metadata ORDER BY updated_at DESC")
            return [{"id": row[0], "name": row[1]} for row in cursor.fetchall()]

    def create_thread(self, thread_id=None, name="新会话"):
        """创建或更新会话"""
        if not thread_id:
            thread_id = str(uuid.uuid4())
        
        with self._get_conn() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO thread_metadata (thread_id, name, updated_at) VALUES (?, ?, ?)", 
                (thread_id, name, datetime.now())
            )
            conn.commit()
        return thread_id

    def rename_thread(self, thread_id, new_name):
        with self._get_conn() as conn:
            conn.execute(
                "UPDATE thread_metadata SET name = ?, updated_at = CURRENT_TIMESTAMP WHERE thread_id = ?", 
                (new_name, thread_id)
            )
            conn.commit()

    def delete_thread(self, thread_id):
        with self._get_conn() as conn:
            conn.execute("DELETE FROM thread_metadata WHERE thread_id = ?", (thread_id,))
            # 顺便清理 LangGraph 的存储（如果都在同一个库的话）
            try:
                conn.execute("DELETE FROM checkpoints WHERE thread_id = ?", (thread_id,))
                conn.execute("DELETE FROM writes WHERE thread_id = ?", (thread_id,))
            except Exception:
                pass
            conn.commit()

# 全局单例
chat_storage = ChatHistoryStorage()