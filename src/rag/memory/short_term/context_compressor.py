"""
上下文压缩器

负责在对话历史过长时进行压缩，保持在Token限制内。

支持的压缩策略：
1. llm_only: 使用LLM生成摘要
2. rule_only: 使用规则进行裁剪（保留最近的消息）
3. hybrid: 先规则裁剪，再LLM摘要
"""

import json
import time
from typing import List, Optional

from loguru import logger

from src.rag.memory.config import MemoryConfig, get_memory_config


class ContextCompressor:
    """上下文压缩器"""

    def __init__(self, config: Optional[MemoryConfig] = None):
        self.config = config or get_memory_config()
        self._llm_client = None
        self._strategy = self.config.short_term_compression_strategy

    @property
    def _llm(self):
        """懒加载 LLM 客户端"""
        if self._llm_client is None:
            from openai import AsyncOpenAI
            api_key = self.config.llm_api_key
            if not api_key:
                logger.warning("ContextCompressor LLM API key not configured, will use rule_only strategy")
                self._llm_client = None
                return None
            
            self._llm_client = AsyncOpenAI(
                api_key=api_key,
                base_url=self.config.llm_api_base or None,
                timeout=self.config.llm_timeout,
            )
        return self._llm_client

    async def compress(
        self,
        messages: List[dict],
        max_tokens: int,
        current_token_count: int,
    ) -> tuple[List[dict], int]:
        """
        压缩对话上下文

        Args:
            messages: 当前消息列表
            max_tokens: 目标最大Token数
            current_token_count: 当前Token计数

        Returns:
            (压缩后的消息列表, 新的Token计数)
        """
        if not messages:
            return [], 0

        logger.debug(
            f"开始上下文压缩: 消息数={len(messages)}, 当前Token={current_token_count}, 目标={max_tokens}, 策略={self._strategy}"
        )

        # 根据策略选择压缩方式
        if self._strategy == "llm_only":
            return await self._compress_with_llm(messages, max_tokens)
        elif self._strategy == "rule_only":
            return self._compress_with_rules(messages, max_tokens)
        else:  # hybrid
            return await self._compress_hybrid(messages, max_tokens)

    async def _compress_with_llm(self, messages: List[dict], max_tokens: int) -> tuple[List[dict], int]:
        """
        使用 LLM 生成摘要进行压缩

        将对话历史压缩为一条或几条摘要消息
        """
        if not self._llm:
            # 降级到规则压缩
            return self._compress_with_rules(messages, max_tokens)

        try:
            # 将消息转换为对话字符串
            dialogue = ""
            for msg in messages:
                role = msg.get("role", "user")
                content = msg.get("content", "")
                dialogue += f"[{role}] {content}\n"

            prompt = f"""请将以下对话历史压缩为简洁的摘要。

对话历史：
{dialogue}

要求：
1. 保留关键信息和上下文要点
2. 保持对话逻辑连贯
3. 不要添加额外信息
4. 输出格式为JSON数组，每个元素包含 role 和 content：
[
  {{"role": "system", "content": "对话摘要：..."}}
]
"""

            response = await self._call_llm(prompt)
            summary_messages = self._parse_summary(response)

            if summary_messages:
                # 估算新的Token数
                new_count = sum(self._estimate_tokens(m["content"]) for m in summary_messages)
                logger.info(f"LLM压缩完成: 原消息数={len(messages)}, 新消息数={len(summary_messages)}")
                return summary_messages, new_count
            else:
                # 解析失败，降级到规则压缩
                return self._compress_with_rules(messages, max_tokens)

        except Exception as e:
            logger.error(f"LLM压缩失败，降级到规则压缩: {e}")
            return self._compress_with_rules(messages, max_tokens)

    def _compress_with_rules(self, messages: List[dict], max_tokens: int) -> tuple[List[dict], int]:
        """
        使用规则进行压缩

        策略：
        1. 保留系统消息（通常包含重要指令）
        2. 保留最近的N条消息
        3. 计算Token数，直到达到上限
        """
        # 分离系统消息和普通消息
        system_messages = [m for m in messages if m.get("role") == "system"]
        non_system_messages = [m for m in messages if m.get("role") != "system"]

        # 从最新消息开始累加
        result: List[dict] = []
        token_count = 0

        # 先加入系统消息
        for msg in system_messages:
            msg_tokens = self._estimate_tokens(msg.get("content", ""))
            if token_count + msg_tokens <= max_tokens:
                result.append(msg)
                token_count += msg_tokens

        # 从后往前加入非系统消息
        for msg in reversed(non_system_messages):
            msg_tokens = self._estimate_tokens(msg.get("content", ""))
            if token_count + msg_tokens <= max_tokens:
                result.insert(len(system_messages), msg)  # 插入到系统消息之后
                token_count += msg_tokens
            else:
                # 如果空间不够，尝试生成一条摘要
                if token_count < max_tokens * 0.5:  # 如果还有一半以上空间
                    summary = self._simple_summarize(non_system_messages[-10:])  # 取最近10条
                    summary_tokens = self._estimate_tokens(summary)
                    if summary_tokens <= max_tokens - token_count:
                        summary_msg = {
                            "role": "system",
                            "content": summary,
                            "is_summary": True,
                            "timestamp": int(time.time()),
                        }
                        result.append(summary_msg)
                        token_count += summary_tokens
                break

        logger.info(f"规则压缩完成: 原消息数={len(messages)}, 新消息数={len(result)}, Token={token_count}")
        return result, token_count

    async def _compress_hybrid(self, messages: List[dict], max_tokens: int) -> tuple[List[dict], int]:
        """
        混合压缩策略

        1. 先用规则裁剪到大约目标的1.5倍
        2. 再用LLM生成摘要
        """
        # 第一步：规则裁剪到目标的1.5倍
        target_for_rule = int(max_tokens * 1.5)
        rule_compressed, _ = self._compress_with_rules(messages, target_for_rule)

        # 第二步：LLM摘要
        return await self._compress_with_llm(rule_compressed, max_tokens)

    def _simple_summarize(self, messages: List[dict]) -> str:
        """
        简单的规则摘要

        将多条消息合并为一条摘要
        """
        if not messages:
            return ""

        user_messages = [m for m in messages if m.get("role") == "user"]
        assistant_messages = [m for m in messages if m.get("role") == "assistant"]

        summary_parts = []
        
        if user_messages:
            user_content = "; ".join(m.get("content", "")[:100] for m in user_messages)
            summary_parts.append(f"用户询问: {user_content}")
        
        if assistant_messages:
            assistant_content = "; ".join(m.get("content", "")[:100] for m in assistant_messages)
            summary_parts.append(f"助手回复: {assistant_content}")

        if summary_parts:
            return "[对话摘要] " + "；".join(summary_parts)
        return ""

    def _estimate_tokens(self, text: str) -> int:
        """估算Token数"""
        if not text:
            return 0
        # 使用字符数/4作为粗略估算
        return len(text) // 4

    async def _call_llm(self, prompt: str) -> str:
        """调用LLM获取回复"""
        if not self._llm:
            return ""
        
        response = await self._llm.chat.completions.create(
            model=self.config.llm_model_name,
            messages=[
                {
                    "role": "system",
                    "content": "你是一个对话摘要专家。请将对话历史压缩为简洁的摘要。",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.3,
            timeout=self.config.llm_timeout,
        )
        return response.choices[0].message.content or ""

    @staticmethod
    def _parse_summary(response: str) -> List[dict]:
        """解析LLM返回的摘要JSON"""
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
            logger.warning(f"解析摘要失败: {response[:200]}")
            return []