"""
RAG 模块主入口

启动 FastAPI 服务，挂载 RAG 路由。

启动方式:
    python main.py
    或
    uvicorn main:app --host 0.0.0.0 --port 8000 --reload
"""

import sys
from pathlib import Path

from dotenv import load_dotenv

# 确保项目根目录在 Python 路径中
PROJECT_ROOT = str(Path(__file__).resolve().parent)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

load_dotenv(Path(PROJECT_ROOT) / ".env")

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from route.rag_router import router as rag_router
from route.memory_router import router as memory_router
from route.agent_router import router as agent_router
from src.rag.config import get_rag_config

@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    logger.info("RAG 模块启动中...")

    # 初始化插件管理器（热加载）
    try:
        from src.rag.agent.tools.plugin_manager import get_plugin_manager
        plugin_manager = get_plugin_manager()
        await plugin_manager.initialize()

        # 启动文件监控
        config = get_rag_config()
        if config.get("plugins.watch_enabled", True):
            plugin_manager.start_watching()
            logger.info("插件热加载文件监控已启动")
    except Exception as e:
        logger.warning(f"插件管理器初始化失败: {e}")

    # ========== 预加载优化：将耗时操作提前到启动阶段 ==========
    try:
        import time
        preload_start = time.time()
        
        # 1. 预加载 LLM 客户端
        logger.info("预加载 LLM 客户端...")
        from src.rag.llm.llm_router import get_llm_router
        llm_router = get_llm_router()
        await llm_router.preinitialize()
        
        # 2. 预加载 RAGService（包含 Embedding 模型、Reranker 模型、知识库元数据）
        logger.info("预加载 RAGService...")
        from src.rag.api.rag_service import get_rag_service
        rag_service = get_rag_service()
        await rag_service.preload()
        
        # 3. 预初始化 RAGAgent 和 ToolSelector
        logger.info("预初始化 RAGAgent 和 ToolSelector...")
        from src.rag.agent.core.rag_agent import get_rag_agent
        from src.rag.agent.tools.tool_selector import get_tool_selector
        get_rag_agent()  # 创建全局 Agent 实例
        get_tool_selector()  # 创建全局工具选择器实例
        
        preload_end = time.time()
        logger.info(f"所有组件预加载完成，耗时 {preload_end - preload_start:.2f} 秒")
        
    except Exception as e:
        logger.warning(f"预加载过程中出现异常（非致命，服务可继续运行）: {e}")

    yield

    # 关闭时清理资源
    logger.info("RAG 模块关闭中...")

    # 关闭插件管理器
    try:
        from src.rag.agent.tools.plugin_manager import get_plugin_manager
        plugin_manager = get_plugin_manager()
        await plugin_manager.close()
    except Exception as e:
        logger.warning(f"关闭插件管理器时出错: {e}")

    try:
        from src.rag.api.rag_service import get_rag_service
        await get_rag_service().close()
    except Exception as e:
        logger.warning(f"关闭 RAG 服务时出错: {e}")
    try:
        from src.rag.metadata_store.postgres_store import get_postgres_store
        await get_postgres_store().disconnect()
    except Exception as e:
        logger.warning(f"关闭 PostgreSQL 连接时出错: {e}")
    logger.info("RAG 模块已关闭")


app = FastAPI(
    title="RAG 知识库服务",
    description="企业级 RAG 模块 - 支持 PDF 文档处理、混合检索、权限控制、Agent 记忆管理",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS 中间件（从配置读取允许的域名）
config = get_rag_config()
allowed_origins = config.get("server.cors.allowed_origins", ["http://localhost:8000"])
allow_credentials = config.get("server.cors.allow_credentials", True)
allow_methods = config.get("server.cors.allow_methods", ["GET", "POST", "PUT", "DELETE", "OPTIONS"])
allow_headers = config.get("server.cors.allow_headers", ["*"])

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=allow_credentials,
    allow_methods=allow_methods,
    allow_headers=allow_headers,
)
logger.info(f"CORS 配置: allowed_origins={allowed_origins}")

# 挂载路由
app.include_router(rag_router)
app.include_router(memory_router)
app.include_router(agent_router)
app.include_router(rag_router, prefix="/api")
app.include_router(memory_router, prefix="/api")
app.include_router(agent_router, prefix="/api")


@app.get("/", tags=["Root"])
async def root():
    """根路径"""
    return {
        "service": "RAG Knowledge Base Service",
        "version": "1.0.0",
        "docs": "/docs",
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
