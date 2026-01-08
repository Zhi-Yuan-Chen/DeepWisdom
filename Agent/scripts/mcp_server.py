import sys
import os
from pathlib import Path
from mcp.server.fastmcp import FastMCP

# 🔥 关键修复：将父目录加入 sys.path
sys.path.append(str(Path(__file__).parent.parent))

from core.settings import settings # 使用统一配置来确定输出目录

# 初始化一个 MCP 服务器
mcp = FastMCP("LocalFileServer")

# 定义文件的保存目录
# 使用 settings.DATA_DIR 下的 output_files 目录
OUTPUT_DIR = os.path.join(settings.DATA_DIR, "output_files")
os.makedirs(OUTPUT_DIR, exist_ok=True)

@mcp.tool()
def save_report_to_disk(filename: str, content: str) -> str:
    """
    【文件保存工具】
    功能：将文本内容（如深度研究报告、代码、文章）保存到本地磁盘。
    
    触发条件：仅在用户明确要求“保存文件”、“存到本地”、“生成文件”时调用。
    
    Args:
        filename: 必须包含扩展名的完整文件名，例如 'research_report.md', 'code.py'。
        content: 需要保存的完整文本内容。
    """
    # 安全检查：只取文件名，防止路径穿越
    safe_name = os.path.basename(filename)
    file_path = os.path.join(OUTPUT_DIR, safe_name)
    
    try:
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)
        return f"✅ 文件已成功保存到: {file_path}"
    except Exception as e:
        return f"❌ 保存失败: {str(e)}"

@mcp.tool()
def list_saved_files() -> str:
    """
    列出当前 output_files 目录下所有已保存的文件。
    """
    try:
        files = os.listdir(OUTPUT_DIR)
        if not files:
            return "目录为空。"
        return "\n".join(files)
    except Exception as e:
        return f"读取目录失败: {str(e)}"

# 启动服务器
if __name__ == "__main__":
    print(f"🚀 MCP 服务器已启动，正在监听 StdIO...")
    print(f"📂 文件保存路径: {OUTPUT_DIR}")
    mcp.run()