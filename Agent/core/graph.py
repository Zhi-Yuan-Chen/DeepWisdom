import sqlite3
import os
import asyncio
from datetime import datetime
from langchain_core.messages import SystemMessage, ToolMessage, AIMessage, HumanMessage
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode
from langgraph.checkpoint.sqlite import SqliteSaver
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import tool

from streamlit.runtime.scriptrunner import add_script_run_ctx

from core.state import AgentState
from core.llm_manager import get_llm
from core.settings import settings
from core.memory_manager import memory_manager 
from core.prompts import AGENT_SYSTEM_PROMPT, DEEP_RESEARCH_MODE_SUFFIX

from tools.search_tool import get_tools as get_search_tools
from tools.research_plugin import deep_research_tool 
from tools.mcp_tool import get_mcp_tools
from tools.memory_tool import get_memory_tools
from tools.image_gen_tool import get_image_tools


_ST_CTX = None

def set_streamlit_context(ctx):
    global _ST_CTX
    _ST_CTX = ctx

# --- Deep Research 同步包装器 ---
@tool
def deep_research_sync_wrapper(topic: str):
    """
    [深度研究] 针对复杂问题进行广泛的互联网搜索、阅读和总结。
    当你需要一份详细的报告，或者本地知识库无法回答且 web_search 信息太零散时，请使用此工具。
    """
    print(f"🚀 [SyncWrapper] 正在启动深度研究: {topic}...")
    if _ST_CTX:
        try:
            add_script_run_ctx(ctx=_ST_CTX)
        except Exception as e:
            print(f"⚠️ [SyncWrapper] 挂载上下文失败: {e}")

    try:
        return asyncio.run(deep_research_tool.ainvoke({"topic": topic}))
    except RuntimeError:
        import nest_asyncio
        nest_asyncio.apply()
        return asyncio.run(deep_research_tool.ainvoke({"topic": topic}))

deep_research_sync_wrapper.name = deep_research_tool.name

# --- 工具初始化 ---
all_tools = get_search_tools() + get_memory_tools() + [deep_research_sync_wrapper] + get_mcp_tools() + get_image_tools()
tool_node = ToolNode(all_tools)

def call_model(state: AgentState, config: RunnableConfig):
    messages = state["messages"]
    
    # ============================================================
    # 1. 生图工具结果的“短路”处理
    # ============================================================
    if len(messages) > 0:
        last_message = messages[-1]
        if isinstance(last_message, ToolMessage) and last_message.name == "generate_image":
            print("🎨 检测到生图工具结果，直接作为最终回复输出。")
            final_response = AIMessage(content=last_message.content)
            return {"messages": [final_response]}
    # ============================================================

    is_deep_mode = config.get("configurable", {}).get("deep_research_mode", False)
    
    latest_content = ""
    for msg in reversed(messages):
        if msg.type == "human":
            latest_content = msg.content if isinstance(msg.content, str) else msg.content[0]["text"]
            break
            
    user_profile = memory_manager.get_profile_str()
    relevant_memories = "暂无相关回忆"
    if latest_content:
        relevant_memories = memory_manager.search_relevant_memories(latest_content)
    current_time = datetime.now().strftime("%Y-%m-%d %H:%M")

    base_prompt = AGENT_SYSTEM_PROMPT.format(
        current_time=current_time,
        user_profile=user_profile,
        relevant_memories=relevant_memories
    )

    if is_deep_mode:
        base_prompt += DEEP_RESEARCH_MODE_SUFFIX

    sys_msg = SystemMessage(content=base_prompt)
    
    available_tools = get_search_tools() + get_memory_tools() + get_mcp_tools() + get_image_tools()
    if is_deep_mode:
        available_tools.append(deep_research_sync_wrapper)

    llm = get_llm()
    
    # ============================================================
    # 策略调整：建议模型串行调用，但如果不听，也允许并行
    # ============================================================
    # 1. 尝试 bind_tools(parallel_tool_calls=False)
    #    这会建议模型：哪怕你有 5 个任务，也请一次只输出一个 ToolCall，
    #    做完一个再做下一个。这样是"最安全"的，既不会丢任务，也不会崩 API。
    try:
        llm_with_tools = llm.bind_tools(available_tools, parallel_tool_calls=False)
    except TypeError:
        llm_with_tools = llm.bind_tools(available_tools)

    # 2. 构造 API 请求
    invoke_messages = [sys_msg] + messages
    
    # ============================================================
    # 🔥【API 兼容性修复】
    # ============================================================
    # 当历史记录以 ToolMessage 结尾时，许多 API (如 GLM-4) 会报错：
    # "after tool message, next must be user or assistant message"
    # 我们在这里追加一个临时的 HumanMessage，告诉 LLM 工具跑完了，请总结。
    # 这个消息不会存入数据库，只在本次网络请求中生效。
    if len(messages) > 0 and isinstance(messages[-1], ToolMessage):
        invoke_messages.append(
            HumanMessage(content="(Tool execution finished. Please summarize the result and answer the user.)")
        )
    
    # 3. 调用 LLM
    # 这里不再进行任何截断。如果模型发回了 5 个工具调用，我们就执行 5 个。
    # 由于第一步 memory_manager 已经加锁，数据库不会崩。
    response = llm_with_tools.invoke(invoke_messages)

    return {"messages": [response]}

def should_continue(state: AgentState):
    messages = state["messages"]
    last_message = messages[-1]
    if isinstance(last_message, AIMessage) and last_message.tool_calls:
        return "tools"
    return END

# --- 构建图 ---
workflow = StateGraph(AgentState)
workflow.add_node("agent", call_model)
workflow.add_node("tools", tool_node)
workflow.set_entry_point("agent")
workflow.add_conditional_edges("agent", should_continue)
workflow.add_edge("tools", "agent")

# --- 持久化 ---
conn = sqlite3.connect(settings.DB_CHECKPOINTS_PATH, check_same_thread=False)
memory = SqliteSaver(conn)

graph = workflow.compile(checkpointer=memory)