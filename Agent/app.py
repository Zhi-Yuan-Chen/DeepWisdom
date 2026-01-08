import streamlit as st
import uuid
import base64
from langchain_core.messages import HumanMessage, AIMessage, ToolMessage
from streamlit.runtime.scriptrunner import get_script_run_ctx, add_script_run_ctx

# 导入核心模块
from core.graph import graph, set_streamlit_context
from core.storage import chat_storage  # 使用我们封装好的存储类
from core.settings import settings

# --- 页面配置 ---
st.set_page_config(page_title="星云智算 AI 助手", layout="wide", page_icon="🤖")
st.title("🤖 星云智算内部助手 (Nebula AI Agent)")

# --- 初始化 Session State ---
if "init_done" not in st.session_state:
    st.session_state.init_done = True

if "thread_id" not in st.session_state:
    # 默认创建一个新会话
    new_id = str(uuid.uuid4())
    chat_storage.create_thread(new_id)
    st.session_state.thread_id = new_id

if "deep_mode" not in st.session_state:
    st.session_state.deep_mode = settings.DEEP_MODE

if "uploader_key" not in st.session_state:
    st.session_state.uploader_key = str(uuid.uuid4())

# --- 辅助函数 ---
def encode_image(uploaded_file):
    return base64.b64encode(uploaded_file.getvalue()).decode('utf-8')

# --- 侧边栏 UI ---
with st.sidebar:
    st.header("⚙️ 设置")
    st.session_state.deep_mode = st.toggle("🚀 深度研究模式", value=st.session_state.deep_mode)
    
    st.divider()
    
    st.markdown("### 🖼️ 多模态输入")
    uploaded_img = st.file_uploader(
        "上传图片", 
        type=["jpg", "jpeg", "png", "webp"],
        key=st.session_state.uploader_key
    )
    if uploaded_img:
        st.image(uploaded_img, caption="预览", use_container_width=True)

    st.divider()
    
    col_new, col_refresh = st.columns([0.8, 0.2])
    with col_new:
        if st.button("➕ 新建对话", use_container_width=True, type="primary"):
            new_id = str(uuid.uuid4())
            chat_storage.create_thread(new_id)
            st.session_state.thread_id = new_id
            st.rerun()
    with col_refresh:
        if st.button("🔄"): st.rerun()
            
    st.write("---")
    st.caption("🗂️ 历史对话列表")
    
    # 获取历史记录 (调用 storage)
    threads = chat_storage.get_all_threads()
    
    for t in threads:
        t_id = t['id']
        t_name = t['name']
        col_select, col_menu = st.columns([0.85, 0.15])
        is_active = (t_id == st.session_state.thread_id)
        btn_label = f"🟢 {t_name}" if is_active else t_name
        
        with col_select:
            if st.button(btn_label, key=f"sel_{t_id}", use_container_width=True):
                st.session_state.thread_id = t_id
                st.rerun()
        with col_menu:
            with st.popover("⋮", use_container_width=True):
                new_name = st.text_input("重命名", value=t_name, key=f"ren_input_{t_id}")
                if st.button("确认", key=f"ren_btn_{t_id}"):
                    chat_storage.rename_thread(t_id, new_name)
                    st.rerun()
                
                if st.button("🗑️ 删除", key=f"del_{t_id}", type="primary"):
                    chat_storage.delete_thread(t_id)
                    # 如果删除了当前会话，重置 ID
                    if st.session_state.thread_id == t_id:
                        st.session_state.thread_id = str(uuid.uuid4())
                        chat_storage.create_thread(st.session_state.thread_id)
                    st.rerun()

# --- 主界面逻辑 ---
config = {"configurable": {"thread_id": st.session_state.thread_id, "deep_research_mode": st.session_state.deep_mode}}

try:
    current_state = graph.get_state(config)
    messages = current_state.values.get("messages", []) if current_state.values else []
except Exception: 
    messages = []

if not messages:
    st.info("👋 欢迎！我是你的全能助手。支持文字与图片输入。")

# 渲染历史消息
for msg in messages:
    if isinstance(msg, HumanMessage):
        with st.chat_message("user"):
            if isinstance(msg.content, list):
                for item in msg.content:
                    if item.get("type") == "text": st.write(item["text"])
                    elif item.get("type") == "image_url": st.image(item["image_url"]["url"], width=300)
            else:
                st.write(msg.content)
    elif isinstance(msg, AIMessage):
        if msg.content:
            with st.chat_message("assistant"):
                st.markdown(msg.content)
        if msg.tool_calls:
            with st.chat_message("assistant"):
                with st.status("🔧 调用工具中...", expanded=False):
                    st.write(msg.tool_calls)
    elif isinstance(msg, ToolMessage):
        # 只有 Deep Research 的结果我们特判一下，其他的只在 Status 里显示
        if msg.name == "deep_research_tool":
            with st.chat_message("assistant"):
                 with st.expander(f"✅ 深度研究报告", expanded=False):
                    st.text(msg.content[:500] + "...")

# --- 输入处理 ---
if prompt := st.chat_input("请输入你的问题..."):
    # 确保当前会话在库里 (防止冷启动)
    chat_storage.create_thread(st.session_state.thread_id)
    
    with st.chat_message("user"):
        st.write(prompt)
        if uploaded_img: st.image(uploaded_img, width=300)
    
    with st.chat_message("assistant"):
        ctx = get_script_run_ctx()
        set_streamlit_context(ctx)
        
        # 构造输入
        if uploaded_img:
            base64_img = encode_image(uploaded_img)
            content_payload = [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64_img}"}}
            ]
            inputs = {"messages": [HumanMessage(content=content_payload)]}
            should_reset_uploader = True
        else:
            inputs = {"messages": [HumanMessage(content=prompt)]}
            should_reset_uploader = False
            
        processed_ids = set()
        
        # 流式执行
        for event in graph.stream(inputs, config=config, stream_mode="values"):
            new_messages = event.get("messages")
            if not new_messages: continue
            last_msg = new_messages[-1]
            
            # 简单的去重显示逻辑
            msg_id = last_msg.id or hash(str(last_msg.content))
            if msg_id in processed_ids: continue
            processed_ids.add(msg_id)
            
            if isinstance(last_msg, AIMessage):
                if last_msg.content: st.markdown(last_msg.content)
            elif isinstance(last_msg, ToolMessage):
                 if last_msg.name != "deep_research_tool":
                     with st.status(f"✅ 工具 {last_msg.name} 执行完毕", expanded=False):
                        st.code(last_msg.content[:500])
        
        if should_reset_uploader:
            st.session_state.uploader_key = str(uuid.uuid4())
            st.rerun()