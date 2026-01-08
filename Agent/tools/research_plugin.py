import streamlit as st
from langchain_core.tools import tool
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

from core.llm_manager import get_llm
from tools.search_tool import web_search
# 🔥 新增导入：提示词
from core.prompts import RESEARCH_PLAN_PROMPT, RESEARCH_REPORT_PROMPT

llm = get_llm(temperature=0.3)

@tool
async def deep_research_tool(topic: str) -> str:
    """
    针对复杂主题进行深度研究。
    """
    # 创建一个状态容器，包裹整个研究过程
    with st.status(f"🕵️‍♂️ 深度研究启动: {topic}", expanded=True) as status:
        
        # --- 1. 拆解计划 ---
        st.write("🤔 正在思考研究路径...")
        
        # 🔥 修改：使用导入的提示词
        plan_prompt = ChatPromptTemplate.from_template(RESEARCH_PLAN_PROMPT)
        
        planner = plan_prompt | llm | StrOutputParser()
        plan_result = await planner.ainvoke({"topic": topic})
        
        queries = [q.strip() for q in plan_result.split('\n') if q.strip()]
        
        st.markdown("### 📋 研究拆解计划")
        for q in queries:
            st.markdown(f"- 🔍 `{q}`")
        
        st.divider()

        # --- 2. 执行搜索 ---
        search_results = []
        for q in queries:
            st.write(f"🌐 正在搜索: **{q}** ...")
            try:
                res = await web_search.ainvoke(q)
                search_results.append(f"【Query: {q}】\n{res}\n")
                
                with st.expander(f"📄 查看搜索结果: {q}", expanded=False):
                    st.text(res)
                    
            except Exception as e:
                st.error(f"❌ 搜索失败: {e}")

        full_context = "\n".join(search_results)
        
        # --- 3. 生成报告 ---
        st.write("✍️ 正在根据素材撰写最终报告...")
        
        # 🔥 修改：使用导入的提示词
        report_prompt = ChatPromptTemplate.from_template(RESEARCH_REPORT_PROMPT)
        
        reporter = report_prompt | llm | StrOutputParser()
        final_report = await reporter.ainvoke({"topic": topic, "context": full_context})
        
        status.update(label="✅ 深度研究任务完成", state="complete", expanded=False)

    return final_report