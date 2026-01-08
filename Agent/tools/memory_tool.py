from langchain_core.tools import tool
from core.memory_manager import memory_manager

@tool
def update_profile(key: str, value: str) -> str:
    """
    【事实记忆工具】
    当用户明确提及自己的固定属性时调用。
    Args:
        key: 属性名，例如 "name", "job", "email"
        value: 属性值，例如 "Alice", "Python Developer"
    """
    return memory_manager.update_profile(key, value)

@tool
def save_insight(content: str) -> str:
    """
    【片段记忆工具】
    当用户分享了一段经历、观点、或者一段重要的对话内容时调用。
    Args:
        content: 需要记住的完整内容。
    """
    return memory_manager.add_memory_fragment(content)

# ⚠️ 注意：这里只导出工具，不要导出 get_profile_str，那个是 Manager 的活
def get_memory_tools():
    return [update_profile, save_insight]