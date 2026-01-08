
---

# Nebula AI Agent (星云智算内部助手)
![](./assets/introduction.png)

## 📖 项目简介

Nebula AI Agent 是一个基于 **LangGraph** 和 **Streamlit** 构建的企业级智能体。它模拟了“星云智算”公司的内部助手场景，不仅具备通用的多轮对话能力，还集成了 RAG（检索增强生成）、多模态交互、长期记忆、深度研究以及 MCP工具扩展等高级特性。

本项目旨在探索 Agent 的各种边界能力，实现从简单的问答机器向自主智能体的进化。

---

## 🛠️ 技术栈

* **核心框架**: [LangChain](https://www.langchain.com/) / [LangGraph](https://langchain-ai.github.io/langgraph/) (状态机管理)
* **前端界面**: [Streamlit](https://streamlit.io/)
* **向量数据库**: [Qdrant](https://qdrant.tech/) (本地运行)
* **LLM 模型**: 兼容 OpenAI 接口的模型 (如 GLM-4.5V, GPT-4o)
* **协议标准**: [Model Context Protocol (MCP)](https://modelcontextprotocol.io/)
* **搜索服务**: 博查 (Bocha) API

---

## 🚀 实现详情与功能对照

本项目严格按照任务要求开发，以下是针对各项要求的具体代码实现解析：

### 一、必做要求

#### 1. 对话能力 (Conversation)

> **要求**：实现可多轮对话，理解上下文，保持最近 2-3 轮语境。

**实现方案：**

* **核心逻辑 (`Agent/core/graph.py`)**: 使用 `LangGraph` 的 `StateGraph` 构建图结构。定义了 `AgentState` 来存储 `messages` 列表。
* **状态管理**: 利用 `SqliteSaver` 作为 Checkpointer，将对话历史持久化到 SQLite 数据库 (`checkpoints.sqlite`)。
* **上下文保持**: 每次调用 LLM 时，LangGraph 会自动将历史 `messages` 传递给模型，确保回复连贯。
* **前端交互 (`Agent/app.py`)**: Streamlit 界面通过 Session State 维护 `thread_id`，实现不同会话的切换与历史回溯。

> [此处建议插入：Streamlit 聊天界面的截图，展示多轮对话效果]

#### 2. 搜索能力 (Search)

> **要求**：自动决定何时调用搜索，支持本地文档检索和网络搜索。

**实现方案：**

* **工具路由**: 在 `Agent/tools/search_tool.py` 中实现了两个工具：
* `web_search`: 调用 Bocha API 进行互联网搜索（查天气、新闻）。
![](./assets/webSearch.png)

* `local_knowledge_search`: 基于 Qdrant 的 RAG 实现，检索 `Nebula.md` 等本地企业文档。
![](./assets/localRAG.png)

* **智能决策**: 在 `Agent/core/prompts.py` 的 System Prompt 中明确了原则：“优先本地（涉及公司内部信息），谨慎联网（涉及外部公开信息）”。LLM 基于语义判断自动选择调用哪个工具。

* **知识库构建 (`Agent/scripts/build_knowledge.py`)**: 实现了自动读取 `docs/` 目录下的 Markdown 文件，通过 RecursiveCharacterTextSplitter 切分并存入 Qdrant 向量库。

---

### 二、加分项 (Advanced Features)

#### 1. Memory (长期记忆)

> **要求**：记录用户偏好、背景，并在后续对话中使用。

**实现方案：**

* **双层记忆架构 (`Agent/core/memory_manager.py`)**:
* **结构化画像 (Profile)**: 使用 SQLite 存储显性属性（如用户姓名、职位）。通过工具 `update_profile` 更新。
* **碎片化记忆 (Insight)**: 使用 Qdrant 存储非结构化的对话片段（如用户的观点、经历）。通过工具 `save_insight` 存入。
![](./assets/memory.png)


* **记忆读取**: 在 `graph.py` 的 `call_model` 阶段，动态读取用户画像和相关的记忆片段，直接注入到 System Prompt 中，使 Agent 能够“记得”用户是谁。
![](./assets/readMemory.png)

#### 2. 多模态 (Multimodal)

> **要求**：理解或生成非文本模态。

**实现方案：**

* **多模态理解 (Vision)**:
* 在 `Agent/app.py` 中，允许用户上传图片。
* 图片被编码为 Base64 格式，封装进 `HumanMessage` 传递给支持视觉的模型（如 GLM-4V）。Prompt 中指示模型“直接看图”，支持 OCR 和物体识别。可以同时使用模型本身的知识库跟`search_tool`的能力.
![](./assets/picSearch.png)



* **多模态生成 (Image Generation)**:
* 实现工具 `Agent/tools/image_gen_tool.py`。
* 调用 Pollinations AI 接口，根据 Prompt 动态生成图片 URL。
* Agent 返回 Markdown 图片链接，Streamlit 直接渲染显示。
![](./assets/picGen.png)


#### 3. 深度研究 (Deep Research)

> **要求**：针对复杂主题展开研究，自动生成子任务并归纳。

**实现方案：**

* **独立流程 (`Agent/tools/research_plugin.py`)**: 借鉴 DeepResearch 思想，设计了一个子 Agent。
* **执行逻辑**:
1. **Plan**: 根据用户主题，利用 LLM 生成 3 个具体的搜索 Query。
2. **Execute**: 并发或顺序执行网络搜索。
3. **Report**: 获取所有搜索内容的上下文，利用专门的 Prompt 汇总生成一份 Markdown 深度报告。


* **UI 反馈**: 在 Streamlit 中使用 `st.status` 组件实时展示“思考路径 -> 搜索中 -> 撰写报告”的全过程。

![](./assets/deepresearch.png)

#### 4. 工具使用 (MCP Integration)

> **要求**：通过 MCP 连接外部 Server 获得能力。

**实现方案：**

* **Server 端 (`Agent/scripts/mcp_server.py`)**: 使用 `mcp` 库构建了一个标准的文件服务器，提供 `save_report_to_disk` 能力。
* **Client 端 (`Agent/tools/mcp_tool.py`)**: 在 Agent 内部实现 MCP Client，通过 Stdio 管道与 Server 通信。
* **应用场景**: 当用户要求“保存文件”时，Agent 自动调用 MCP 工具，将内容持久化到本地硬盘，实现了 Agent 逻辑与系统操作的解耦。
![](./assets/mcp.png)

#### 5. 工程化: LLM 管理

> **要求**：简洁高效管理 Model Provider。

**实现方案：**

* **配置中心 (`Agent/core/settings.py`)**: 统一管理 `OPENAI_API_KEY`、`BASE_URL` 和 `MODEL_NAME`。
* **统一工厂 (`Agent/core/llm_manager.py`)**: 封装 `get_llm()` 函数。
* 无论在主 Agent (`graph.py`) 还是插件 (`research_plugin.py`) 中，都通过此函数获取模型实例。
* 只需修改 `.env` 文件，即可一键切换底层模型（如从 GPT-4 切换到 GLM-4 或 DeepSeek），无需修改业务代码。

---

## 📂 目录结构说明

```text
Agent/
├── .env                    # 环境变量 (Key, Base URL)
├── app.py                  # Streamlit 启动入口
├── core/                   # 核心架构层
│   ├── graph.py            # LangGraph 状态图定义
│   ├── llm_manager.py      # LLM 统一管理工厂
│   ├── memory_manager.py   # 记忆管理 (SQLite + Qdrant)
│   ├── prompts.py          # 提示词仓库
│   ├── settings.py         # 配置加载
│   ├── state.py            # State 类型定义
│   └── storage.py          # 会话元数据存储
├── docs/                   # 本地知识库源文件 (Markdown)
├── scripts/                # 独立脚本
│   ├── build_knowledge.py  # 知识库构建脚本 (RAG Ingestion)
│   └── mcp_server.py       # MCP 服务器进程
└── tools/                  # 工具层
    ├── image_gen_tool.py   # 生图工具
    ├── mcp_tool.py         # MCP 客户端工具
    ├── memory_tool.py      # 记忆读写工具
    ├── research_plugin.py  # 深度研究插件
    └── search_tool.py      # 搜索工具 (Web + Local)

```

## 🏁 快速开始

1. **环境配置**:
```bash
pip install -r requirements.txt
```


2. **配置密钥**:
复制 `.env.example` 为 `.env`，并填入 API Key：
```ini
OPENAI_API_KEY=sk-...
BOCHA_API_KEY=sk-...
```


3. **构建知识库** (可选，用于体验 RAG):
```bash
python scripts/build_knowledge.py
```


4. **启动应用**:
```bash
streamlit run app.py
```



---