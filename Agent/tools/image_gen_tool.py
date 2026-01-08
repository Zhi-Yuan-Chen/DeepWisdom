from langchain_core.tools import tool
import urllib.parse

@tool
def generate_image(prompt: str) -> str:
    """
    【多模态生成工具】
    当用户要求“画一张图”、“生成图片”时调用.
    
    Args:
        prompt: 图片的英文描述提示词（例如: "A futuristic city, cyberpunk style"）。
                如果用户输入中文，请LLM自行翻译成英文后再传入。
    """
    # 对提示词进行 URL 编码
    encoded_prompt = urllib.parse.quote(prompt)
    
    # 🔥 修改点：在 URL 后添加参数控制大小
    # width=512: 设置宽度为 512 像素
    # height=512: 设置高度为 512 像素
    # nologo=true: 尝试移除该 API 的水印
    image_url = f"https://image.pollinations.ai/prompt/{encoded_prompt}?width=128&height=128"
    
    # 返回 Markdown 图片格式，Streamlit 可以直接渲染
    # 由于源图片变小了，Streamlit 渲染时就不会占满整个屏幕了
    return f"🎨 图片生成成功！\n\n![{prompt}]({image_url})"

def get_image_tools():
    return [generate_image]