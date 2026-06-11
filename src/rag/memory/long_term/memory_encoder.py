"""
记忆编码器

负责从会话中提取有价值的信息并转换为长期记忆条目。

核心功能：
1. 从对话历史中识别值得记忆的内容
2. 生成记忆的向量表示（embedding）
3. 评估记忆的重要性分数
4. 分类记忆类型（情景/语义/程序）
"""

import json
from typing import List, Optional

from loguru import logger

from src.rag.memory.config import MemoryConfig, get_memory_config
from src.rag.memory.models import MemoryEntry, MemoryScope, MemoryStatus, MemoryType
from src.rag.memory.models import SessionContext


class MemoryEncoder:
    """记忆编码器 - 从会话中提取和编码长期记忆"""

    def __init__(self, config: Optional[MemoryConfig] = None):
        self.config = config or get_memory_config()
        self._embedder = None
        self._llm_client = None

    @property
    def embedder(self):
        """懒加载 Embedder"""
        if self._embedder is None:
            from src.rag.embedding.embedder import Embedder
            self._embedder = Embedder()
        return self._embedder

    @property
    def _llm(self):
        """懒加载 LLM 客户端"""
        if self._llm_client is None:
            from openai import AsyncOpenAI
            api_key = self.config.llm_api_key
            if not api_key:
                logger.warning("MemoryEncoder LLM API key not configured, will use basic extraction")
                self._llm_client = None
                return None
            
            self._llm_client = AsyncOpenAI(
                api_key=api_key,
                base_url=self.config.llm_api_base or None,
                timeout=self.config.llm_timeout,
            )
        return self._llm_client

    async def encode_from_session(
        self,
        session: SessionContext,
        agent_id: str,
    ) -> List[MemoryEntry]:
        """
        从会话中提取长期记忆

        流程：
        1. 分析对话历史，识别关键信息片段
        2. 对每个片段分类（情景/语义/程序）
        3. 评估重要性分数
        4. 生成 embedding
        5. 创建 MemoryEntry

        Args:
            session: 会话上下文
            agent_id: Agent ID

        Returns:
            提取的记忆条目列表
        """
        if not session.messages:
            return []

        # 1. 提取关键信息片段
        segments = await self._extract_key_segments(session.messages)
        
        if not segments:
            logger.debug("未从会话中提取到关键信息片段")
            return []

        # 2. 为每个片段创建记忆条目
        entries: List[MemoryEntry] = []
        threshold = self.config.long_term_importance_threshold

        for segment in segments:
            importance = segment.get("importance_score", 0.5)
            
            # 过滤低于阈值的记忆
            if importance < threshold:
                continue

            # 确定记忆类型
            mem_type = self._classify_memory_type(segment)
            
            # 确定作用域
            scope = MemoryScope.USER_SPECIFIC if session.user_id else MemoryScope.AGENT_GLOBAL

            # 生成 embedding
            embedding: List[float] = []
            try:
                embedding = await self.generate_embedding(segment["content"])
            except Exception as e:
                logger.warning(f"生成记忆embedding失败: {e}")

            # 创建记忆条目
            entry = MemoryEntry(
                memory_type=mem_type,
                scope=scope,
                content=segment["content"],
                embedding=embedding,
                agent_id=agent_id,
                user_id=session.user_id if scope == MemoryScope.USER_SPECIFIC else "",
                session_id=session.session_id,
                importance_score=importance,
                tags=segment.get("tags", []),
                metadata={
                    "source": "session",
                    "extracted_at": segment.get("timestamp", 0),
                    "confidence": segment.get("confidence", 0.8),
                },
                status=MemoryStatus.ACTIVE,
            )
            entries.append(entry)

        logger.info(f"从会话 {session.session_id} 提取了 {len(entries)} 条长期记忆")
        return entries

    async def _extract_key_segments(self, messages: List[dict]) -> List[dict]:
        """
        从消息列表中提取关键信息片段

        使用 LLM 分析对话历史，识别值得记忆的信息。
        
        Returns:
            关键片段列表，每个片段包含：
            {
                "content": str,
                "importance_score": float (0-1),
                "memory_type": str,
                "tags": list[str],
                "confidence": float,
                "timestamp": int,
            }
        """
        if not messages:
            return []

        # 如果没有配置 LLM，使用简单规则提取
        if not self._llm:
            return self._extract_without_llm(messages)

        # 构建对话历史字符串
        dialogue = ""
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            dialogue += f"[{role}] {content}\n"

        prompt = f"""请分析以下对话历史，提取值得长期记忆的关键信息片段。

对话历史：
{dialogue}

要求：
1. 识别对话中的重要事实、用户偏好、任务进展、学到的知识
2. 每条记忆独立完整，不依赖上下文
3. 为每条记忆评估重要性分数（0-1，越高越重要）
4. 分类记忆类型：episodic（具体事件）、semantic（知识事实）、procedural（流程步骤）
5. 提供相关标签

请以JSON格式输出，数组形式：
[
  {{
    "content": "记忆内容",
    "importance_score": 0.8,
    "memory_type": "semantic",
    "tags": ["标签1", "标签2"],
    "confidence": 0.9,
    "timestamp": 0
  }}
]
"""

        try:
            response = await self._call_llm(prompt)
            return self._parse_segments(response)
        except Exception as e:
            logger.error(f"LLM提取记忆失败，使用降级方案: {e}")
            return self._extract_without_llm(messages)

    def _extract_without_llm(self, messages: List[dict]) -> List[dict]:
        """
        不使用LLM的简单规则提取

        规则：
        1. 提取用户的问题和关键陈述
        2. 提取助手的回答要点
        3. 识别任务相关的信息
        """
        segments = []
        
        for msg in messages:
            role = msg.get("role", "")
            content = msg.get("content", "").strip()
            timestamp = msg.get("timestamp", 0)
            
            if not content:
                continue

            # 简单的重要性评估
            importance = self._estimate_importance(role, content)
            
            if importance < 0.3:
                continue

            # 简单的类型分类
            mem_type = self._simple_classify(content)

            segments.append({
                "content": content,
                "importance_score": importance,
                "memory_type": mem_type.value,
                "tags": self._extract_tags(content),
                "confidence": 0.7,
                "timestamp": timestamp,
            })

        return segments

    def _estimate_importance(self, role: str, content: str) -> float:
        """
        简单的重要性评估规则

        - 用户的问题和明确需求：高重要性
        - 助手的回答：中重要性
        - 系统消息：较低重要性
        - 简短问候：低重要性
        """
        content = content.lower()
        
        # 非常简短的消息
        if len(content) < 10:
            return 0.1
        
        # 问候语
        greetings = ["你好", "hello", "hi", "您好", "再见", "拜拜"]
        if any(g in content for g in greetings):
            return 0.15
        
        # 用户的问题或需求
        question_words = ["什么", "怎么", "如何", "为什么", "哪里", "何时", "谁", "哪个"]
        if role == "user" and any(q in content for q in question_words):
            return 0.7
        
        # 用户提供的信息
        if role == "user":
            return 0.6
        
        # 助手的回答
        if role == "assistant":
            return 0.5
        
        return 0.3

    def _simple_classify(self, content: str) -> MemoryType:
        """
        简单的记忆类型分类
        """
        content = content.lower()
        
        # 程序记忆：包含步骤、流程、操作说明
        procedural_keywords = ["步骤", "流程", "首先", "然后", "接下来", "最后", 
                               "需要", "应该", "必须", "操作", "执行"]
        if any(k in content for k in procedural_keywords):
            return MemoryType.PROCEDURAL
        
        # 语义记忆：包含事实、定义、知识
        semantic_keywords = ["是", "定义", "表示", "包含", "包括", "指的是", "意思是"]
        if any(k in content for k in semantic_keywords):
            return MemoryType.SEMANTIC
        
        # 默认情景记忆
        return MemoryType.EPISODIC

    def _extract_tags(self, content: str) -> List[str]:
        """从内容中提取简单标签"""
        tags = []
        
        keywords_map = {
            "实验": ["实验", "试验", "测试"],
            "文档": ["文档", "文件", "报告"],
            "流程": ["流程", "步骤", "过程"],
            "知识": ["知识", "定义", "概念"],
            "用户": ["用户", "客户", "需求"],
        }
        
        for tag, keywords in keywords_map.items():
            if any(k in content for k in keywords):
                tags.append(tag)
        
        return tags

    def _classify_memory_type(self, segment: dict) -> MemoryType:
        """将字符串类型转为枚举"""
        type_str = segment.get("memory_type", "episodic")
        try:
            return MemoryType(type_str.lower())
        except ValueError:
            return MemoryType.EPISODIC

    async def generate_embedding(self, text: str) -> List[float]:
        """
        生成文本的向量表示
        
        Args:
            text: 要编码的文本
        
        Returns:
            向量表示（float列表）
        """
        if not text.strip():
            return []
        
        try:
            return self.embedder.embed_query(text)
        except Exception as e:
            logger.warning(f"生成embedding失败: {e}")
            return []

    async def _call_llm(self, prompt: str) -> str:
        """调用LLM获取回复"""
        if not self._llm:
            return ""
        
        response = await self._llm.chat.completions.create(
            model=self.config.llm_model_name,
            messages=[
                {
                    "role": "system",
                    "content": "你是一个记忆提取专家。请分析对话历史，提取值得长期记忆的关键信息。",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=self.config.llm_temperature,
            timeout=self.config.llm_timeout,
        )
        return response.choices[0].message.content or ""

    @staticmethod
    def _parse_segments(response: str) -> List[dict]:
        """解析LLM返回的JSON数组"""
        if not response:
            return []
        
        import re
        
        # 尝试提取JSON代码块
        json_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", response)
        if json_match:
            json_str = json_match.group(1).strip()
        else:
            json_str = response.strip()
        
        try:
            result = json.loads(json_str)
            if isinstance(result, list):
                return result
            elif isinstance(result, dict):
                return [result]
            return []
        except json.JSONDecodeError:
            logger.warning(f"解析记忆片段失败: {response[:200]}")
            return []