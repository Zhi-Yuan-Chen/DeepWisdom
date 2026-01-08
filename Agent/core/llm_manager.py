from langchain_openai import ChatOpenAI
from core.settings import settings

def get_llm(temperature=0.7, streaming=True):
    """
    获取配置好的 LLM 实例。
    """
    if not settings.OPENAI_API_KEY:
        raise ValueError("❌ 未检测到 OPENAI_API_KEY，请检查 .env 文件")

    llm = ChatOpenAI(
        model=settings.MODEL_NAME,
        api_key=settings.OPENAI_API_KEY,
        base_url=settings.OPENAI_BASE_URL,
        temperature=temperature,
        streaming=streaming
    )
    
    return llm

if __name__ == "__main__":
    try:
        llm = get_llm()
        res = llm.invoke("Test connection")
        print(f"✅ Connection successful: {res.content}")
    except Exception as e:
        print(f"❌ Connection failed: {e}")