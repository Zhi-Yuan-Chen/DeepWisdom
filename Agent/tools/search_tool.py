import os
import requests
import json
from langchain_core.tools import tool
from core.memory_manager import memory_manager
from core.settings import settings  # 🔥 修改：引入统一配置

@tool
def web_search(query: str) -> str:
    """
    【博查搜索】仅用于搜索互联网公开信息。
    ⚠️ 禁止使用此工具查询“星云智算”、“Nebula”内部数据、公司密码或行政制度。
    适用：天气、外部新闻、技术文档、通用百科。
    """
    print(f"🔍 [Bocha] 正在搜索: {query}", flush=True)
    
    # 🔥 修改：从 settings 获取 Key
    api_key = settings.BOCHA_API_KEY
    if not api_key:
        return "❌ 错误: 请在 .env 文件中配置 BOCHA_API_KEY"

    url = "https://api.bocha.cn/v1/web-search"
    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json'
    }
    
    payload = {
        "query": query,
        "summary": True,
        "count": 5
    }

    try:
        response = requests.post(url, headers=headers, json=payload, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            web_pages = data.get("data", {}).get("webPages", {}).get("value", [])
            
            if not web_pages:
                return "未找到相关结果。"

            content_list = []
            for page in web_pages:
                title = page.get("name", "无标题")
                link = page.get("url", "#")
                summary = page.get("summary") or page.get("snippet", "暂无摘要")
                
                raw_date = page.get("datePublished", "未知")
                date = raw_date.split('T')[0] if 'T' in raw_date else raw_date
                
                content_list.append(
                    f"Title: {title}\n"
                    f"Link:  {link}\n"
                    f"Date:  {date}\n"
                    f"Info:  {summary}\n"
                    f"------------------"
                )
            
            result_text = "\n".join(content_list)
            print(f"✅ [Bocha] 成功获取 {len(web_pages)} 条结果", flush=True)
            return result_text
            
        else:
            return f"博查接口报错: {response.status_code}"

    except Exception as e:
        return f"搜索请求异常: {str(e)}"

@tool
def local_knowledge_search(query: str) -> str:
    """
    【本地知识库搜索 (RAG)】
    🔥 涉及公司内部信息时**必须**使用此工具！
    包含：
    1. 星云智算 (Nebula AI) 的产品介绍、报价。
    2. 公司行政制度、报销标准、Wi-Fi 密码、考勤规则。
    3. 内部项目（如泰坦计划）的技术文档。
    """
    print(f"📂 [Local RAG] 正在检索文档库: {query}")
    
    # 1. 搜文档 (Nebula.md)
    doc_results = memory_manager.search_knowledge_base(query, limit=3)
    
    # 2. 搜记忆 (过往对话)
    mem_results = memory_manager.search_relevant_memories(query, limit=2)
    
    final_output = ""
    
    if doc_results:
        final_output += f"=== 📚 本地文档匹配 ===\n{doc_results}\n\n"
        
    if mem_results:
        final_output += f"=== 🧠 记忆片段匹配 ===\n{mem_results}\n"
        
    if not final_output:
        return "本地知识库和记忆中均未找到相关信息。请尝试 Web 搜索。"
        
    return final_output

def get_tools():
    return [web_search, local_knowledge_search]