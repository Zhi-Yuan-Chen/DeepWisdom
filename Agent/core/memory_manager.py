import sqlite3
import os
from contextlib import contextmanager
from typing import List
from qdrant_client import QdrantClient, models
from core.settings import settings

# 强制使用 HF 镜像站
os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"

class MemoryManager:
    def __init__(self):
        # 1. 初始化 SQLite 表结构
        self._init_sqlite()

        # 2. 连接 Qdrant
        try:
            self.vector_client = QdrantClient(path=settings.QDRANT_PATH)
            self.memory_col = "agent_memory"
            self.knowledge_col = "agent_knowledge"
            print("✅ 数据库连接成功 (Agent 已就绪)")
        except Exception as e:
            print(f"⚠️ 数据库连接失败: {e}")
            self.vector_client = None

    # 🔥 核心修复：使用上下文管理器，确保每次操作使用独立连接
    # 这样多线程并发写入时，每个线程都有自己的连接，不会死锁
    @contextmanager
    def _get_conn(self):
        conn = sqlite3.connect(settings.DB_MEMORY_PATH, check_same_thread=False)
        try:
            yield conn
        finally:
            conn.close()

    def _init_sqlite(self):
        with self._get_conn() as conn:
            conn.execute('''
                CREATE TABLE IF NOT EXISTS user_profile (
                    key TEXT PRIMARY KEY,
                    value TEXT,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            conn.commit()

    # --- 搜索接口 ---

    def search_knowledge_base(self, query: str, limit: int = 3) -> str:
        """
        🔍 混合检索：语义(Vector) + 关键词(Keyword)
        """
        if not self.vector_client: return "知识库离线"
        
        if not self.vector_client.collection_exists(self.knowledge_col):
            return "知识库为空，请联系管理员运行 build_knowledge.py。"

        unique_results = {}

        try:
            # === 1. 语义检索 ===
            vector_res = self.vector_client.query(
                collection_name=self.knowledge_col,
                query_text=query,
                limit=limit
            )
            for res in vector_res:
                content = getattr(res, "document", "") or res.payload.get("document", "")
                source = res.metadata.get("source", "未知文档")
                if content:
                    unique_results[content] = f"【来源: {source} (语义)】\n{content}"

            # === 2. 关键词检索 ===
            if query.strip():
                keyword_res, _ = self.vector_client.scroll(
                    collection_name=self.knowledge_col,
                    scroll_filter=models.Filter(
                        must=[
                            models.FieldCondition(
                                key="document",
                                match=models.MatchText(text=query)
                            )
                        ]
                    ),
                    limit=limit
                )
                
                for res in keyword_res:
                    content = res.payload.get("document", "")
                    source = res.payload.get("metadata", {}).get("source", "未知文档")
                    
                    if content and content not in unique_results:
                        unique_results[content] = f"【来源: {source} (关键词)】\n{content}"

            if not unique_results: return ""
            
            final_results = list(unique_results.values())[:limit * 2]
            return "\n\n".join(final_results)

        except Exception as e:
            return f"检索出错: {e}"

    def update_profile(self, key: str, value: str):
        # 🔥 修改：使用 _get_conn 获取独立连接
        with self._get_conn() as conn:
            conn.execute('INSERT OR REPLACE INTO user_profile (key, value) VALUES (?, ?)', (key, value))
            conn.commit()
        return f"已更新: {key}"

    def get_profile_str(self) -> str:
        with self._get_conn() as conn:
            cursor = conn.execute('SELECT key, value FROM user_profile')
            rows = cursor.fetchall()
            return "\n".join([f"- {r[0]}: {r[1]}" for r in rows]) if rows else "暂无画像"

    def add_memory_fragment(self, text: str):
        if self.vector_client:
            if not self.vector_client.collection_exists(self.memory_col):
                self.vector_client.create_collection(
                    collection_name=self.memory_col, 
                    vectors_config=self.vector_client.get_fastembed_vector_params()
                )
            self.vector_client.add(self.memory_col, documents=[text], metadata=[{"type": "fragment"}])
            return "已记入。"
        return "记忆库离线"

    def search_relevant_memories(self, query: str, limit: int = 3) -> str:
        if not self.vector_client or not self.vector_client.collection_exists(self.memory_col): return ""
        results = self.vector_client.query(self.memory_col, query_text=query, limit=limit)
        return "\n".join([f"- {res.document}" for res in results]) if results else ""

memory_manager = MemoryManager()