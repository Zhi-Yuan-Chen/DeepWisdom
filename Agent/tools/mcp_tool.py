import sys
import os
import asyncio
import threading
from langchain_core.tools import tool
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from core.settings import settings

# 路径配置
server_script_path = os.path.join(settings.BASE_DIR, "scripts", "mcp_server.py")

server_params = StdioServerParameters(
    command=sys.executable, 
    args=[server_script_path], 
    env=None
)

# --- 内部异步逻辑 ---
async def _save_file_async(filename: str, content: str) -> str:
    print(f"🔌 [MCP Client] 正在连接文件服务器 ({server_script_path})...")
    
    try:
        # 建立连接
        async with stdio_client(server_params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                
                # 调用 MCP Server 的工具
                result = await session.call_tool("save_report_to_disk", arguments={
                    "filename": filename, 
                    "content": content
                })
                
                if result.content:
                    return result.content[0].text
                return "MCP 调用无返回结果。"
    except Exception as e:
        return f"MCP 连接失败: {str(e)}"

# --- 核心修复：线程隔离执行器 ---
def run_async_in_thread(coro):
    """
    在独立线程中运行异步任务。
    ✅ 解决 uvloop 冲突
    ✅ 解决 Streamlit 事件循环冲突
    """
    result = None
    exception = None
    
    def target():
        nonlocal result, exception
        try:
            # 创建全新的标准事件循环，完全隔离于主线程的 uvloop
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            result = loop.run_until_complete(coro)
            loop.close()
        except Exception as e:
            exception = e
            
    t = threading.Thread(target=target)
    t.start()
    t.join()
    
    if exception:
        raise exception
    return result

# --- 暴露给 Agent 的同步工具 ---
@tool
def save_file_tool(filename: str, content: str) -> str:
    """
    【MCP工具】调用外部的文件服务器，将内容保存到本地硬盘。
    当用户说“把报告存下来”、“保存文件”、“写代码保存”时使用此工具。
    """
    try:
        # 使用线程隔离的方式运行
        return run_async_in_thread(_save_file_async(filename, content))
    except Exception as e:
        return f"❌ 工具执行出错: {str(e)}"

def get_mcp_tools():
    return [save_file_tool]