import operator
from typing import Annotated, List, TypedDict, Union
from langchain_core.messages import BaseMessage

# 这里的 add_messages 是 LangGraph 的核心魔法
# 它告诉系统：当有新消息来时，不要覆盖旧的，而是追加（Append）
from langgraph.graph.message import add_messages

class AgentState(TypedDict):
    """
    定义 Agent 的状态（State）。
    这就像是 Agent 的“短期工作记忆”。
    """
    # 1. messages: 存储所有的对话历史（用户输入、AI回复、工具结果）
    messages: Annotated[List[BaseMessage], add_messages]
    
    # 2. user_info: 存储从长期记忆中读取的用户画像（这是加分项 Memory 的关键）
    # 例如："User: Jack, 程序员, 喜欢 Python"
    user_info: str