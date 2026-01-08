import sys
import os
import glob
from pathlib import Path

# 🔥 关键修复：将父目录加入 sys.path，以便能导入 core.settings
# 当前文件在 Agent/scripts/，我们需要将 Agent/ 加入路径
sys.path.append(str(Path(__file__).parent.parent))

from qdrant_client import QdrantClient, models
from langchain_text_splitters import RecursiveCharacterTextSplitter
from core.settings import settings  # 引入统一配置

# 从 settings 获取配置
QDRANT_PATH = settings.QDRANT_PATH
DOCS_DIR = os.path.join(settings.BASE_DIR, "docs")
COLLECTION_NAME = "agent_knowledge"

def build_db():
    print("🚀 开始构建本地知识库...")
    print(f"📂 文档目录: {DOCS_DIR}")
    print(f"💾 数据库路径: {QDRANT_PATH}")
    
    # 1. 初始化向量库客户端
    client = QdrantClient(path=QDRANT_PATH)
    
    # 2. 重建集合
    if client.collection_exists(COLLECTION_NAME):
        client.delete_collection(COLLECTION_NAME)
        print(f"🗑️ 已删除旧集合: {COLLECTION_NAME}")

    client.create_collection(
        collection_name=COLLECTION_NAME,
        vectors_config=client.get_fastembed_vector_params()
    )

    # 创建全文索引 (Payload Index) 以支持关键词搜索
    client.create_payload_index(
        collection_name=COLLECTION_NAME,
        field_name="document",
        field_schema=models.TextIndexParams(
            type="text",
            tokenizer=models.TokenizerType.WORD,
            min_token_len=1,
            max_token_len=20,
            lowercase=True
        )
    )
    print(f"✅ 创建新集合: {COLLECTION_NAME} (已启用全文索引)")

    # 3. 读取文档
    if not os.path.exists(DOCS_DIR):
        print(f"❌ 目录不存在: {DOCS_DIR}")
        return

    md_files = glob.glob(os.path.join(DOCS_DIR, "*.md"))
    if not md_files:
        print("⚠️ 没有找到 .md 文件")
        return

    # 4. 切分器
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=500,
        chunk_overlap=50,
        separators=["\n\n", "\n", "。", "！", "？"]
    )

    all_chunks = []
    metadatas = []

    print(f"📂 发现 {len(md_files)} 个文档，开始处理...")

    for file_path in md_files:
        file_name = os.path.basename(file_path)
        with open(file_path, "r", encoding="utf-8") as f:
            text = f.read()
        
        chunks = text_splitter.split_text(text)
        print(f"  - {file_name}: 切分为 {len(chunks)} 段")
        
        for chunk in chunks:
            all_chunks.append(chunk)
            metadatas.append({"source": file_name, "type": "document"})

    # 5. 存入数据库
    if all_chunks:
        print("💾 正在向量化并存入数据库 (这可能需要一点时间)...")
        client.add(
            collection_name=COLLECTION_NAME,
            documents=all_chunks,
            metadata=metadatas
        )
        print(f"🎉 成功！共 {len(all_chunks)} 个知识片段已入库。")
    else:
        print("⚠️ 没有内容需要入库。")

if __name__ == "__main__":
    build_db()