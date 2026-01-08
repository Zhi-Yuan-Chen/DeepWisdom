import os
from pathlib import Path
from dotenv import load_dotenv

# 加载 .env
env_path = Path(__file__).parent.parent / ".env"
load_dotenv(dotenv_path=env_path)

class Settings:
    # 基础路径
    BASE_DIR = Path(__file__).parent.parent
    DATA_DIR = BASE_DIR / "data"
    
    # LLM 配置
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
    OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL")
    MODEL_NAME = os.getenv("MODEL_NAME", "gpt-3.5-turbo")
    
    # 搜索配置
    BOCHA_API_KEY = os.getenv("BOCHA_API_KEY")
    
    # 数据库路径
    DB_CHECKPOINTS_PATH = str(DATA_DIR / "checkpoints.sqlite")  # LangGraph 状态
    DB_MEMORY_PATH = str(DATA_DIR / "memory.db")            # 用户画像
    QDRANT_PATH = str(DATA_DIR / "qdrant_db")               # 向量库
    
    # 其他
    DEEP_MODE = False  # 默认值

    @staticmethod
    def ensure_dirs():
        """确保数据目录存在"""
        os.makedirs(Settings.DATA_DIR, exist_ok=True)
        os.makedirs(os.path.join(Settings.DATA_DIR, "output_files"), exist_ok=True)

settings = Settings()
settings.ensure_dirs()