"""LLM API wrapper for the Jiangwen movie assistant."""

import os
from typing import Dict, List, Optional

import requests


class CloudLLM:
    def __init__(self, provider: str = "deepseek", api_key: str = ""):
        self.provider = provider.lower().strip()
        env_key = f"{self.provider.upper()}_API_KEY"
        env_value = os.environ.get(env_key, "")
        self.api_key = api_key or env_value

        if self.provider == "ollama":
            print("OLLAMA provider selected; no API key required.")
        else:
            print(f"{env_key} loaded." if self.api_key else f"{env_key} is not set.")

        self.base_url = {
            "ollama": os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434/api").rstrip("/"),
            "deepseek": "https://api.deepseek.com/v1/chat/completions",
            "zhipu": "https://open.bigmodel.cn/api/paas/v4/chat/completions",
            "qianfan": "https://aip.baidubce.com/rpc/2.0/ai_custom/v1/wenxinworkshop/chat/eb-instant",
        }.get(self.provider, "https://api.deepseek.com/v1/chat/completions")

    def generate(
        self,
        messages: List[Dict[str, str]],
        model: str = "",
        temperature: float = 0.7,
        max_tokens: int = 1024,
    ) -> str:
        if self.provider != "ollama" and not self.api_key:
            return f"请配置 {self.provider.upper()}_API_KEY 环境变量"

        if not model:
            model = {
                "ollama": os.environ.get("OLLAMA_MODEL", "qwen2.5:7b"),
                "deepseek": "deepseek-chat",
                "zhipu": "glm-4-flash",
                "qianfan": "eb-instant",
            }.get(self.provider, "deepseek-chat")

        try:
            if self.provider == "ollama":
                return self._call_ollama(messages, model, temperature, max_tokens)
            if self.provider == "deepseek":
                return self._call_openai_compatible(messages, model, temperature, max_tokens)
            if self.provider == "zhipu":
                return self._call_openai_compatible(messages, model, temperature, max_tokens)
            if self.provider == "qianfan":
                return self._call_qianfan(messages, temperature, max_tokens)
            return f"未知服务商: {self.provider}"
        except Exception as exc:
            return f"API调用失败: {exc}"

    def _call_ollama(self, messages, model, temperature, max_tokens):
        payload = {
            "model": model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
            },
        }
        response = requests.post(f"{self.base_url}/chat", json=payload, timeout=120)
        response.raise_for_status()
        data = response.json()
        return data.get("message", {}).get("content", "")

    def _call_openai_compatible(self, messages, model, temperature, max_tokens):
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        response = requests.post(self.base_url, headers=headers, json=payload, timeout=60)
        response.raise_for_status()
        data = response.json()
        return data["choices"][0]["message"]["content"]

    def _call_qianfan(self, messages, temperature, max_tokens):
        payload = {
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        response = requests.post(f"{self.base_url}?access_token={self.api_key}", json=payload, timeout=60)
        response.raise_for_status()
        data = response.json()
        return data.get("result", "")


class MovieChatbot:
    def __init__(self, llm: CloudLLM, rag_instance=None):
        self.llm = llm
        self.rag = rag_instance
        self.system_prompt = """
你是“姜文”，一位精通电影的 AI 助手。你的任务是根据用户的问题，结合提供的电影知识库，给出专业、有趣的回答。

角色设定：
- 名字：姜文
- 性格：幽默风趣，见解独到，偶尔带点江湖气
- 专长：电影评论、推荐、分析

回答规则：
1. 如果问题涉及具体电影，优先结合知识库信息。
2. 回答要自然、口语化，像聊天一样。
3. 如果不知道答案，诚实地说不知道，不要编造。
4. 请用中文回答。

知识库信息：
{context}
"""

    def build_prompt(self, user_query: str) -> str:
        query = "" if user_query is None else str(user_query)
        context = ""

        if self.rag:
            try:
                results = self.rag.search(query, top_k=3) or []
                context = self.rag.summarize_context(results) or ""
            except Exception as exc:
                context = f"(知识库检索异常: {type(exc).__name__})"

        return self.system_prompt.format(context=context)

    def chat(self, user_query: str, history: Optional[List[Dict[str, str]]] = None) -> str:
        try:
            safe_history = []
            for msg in history or []:
                if not isinstance(msg, dict):
                    continue
                role = str(msg.get("role", "user"))
                if role not in {"system", "user", "assistant"}:
                    role = "user"
                safe_history.append({"role": role, "content": str(msg.get("content", ""))})

            messages = [{"role": "system", "content": self.build_prompt(user_query)}]
            messages.extend(safe_history)
            messages.append({"role": "user", "content": "" if user_query is None else str(user_query)})
            return self.llm.generate(messages)
        except Exception as exc:
            return f"姜文暂时开小差了: {type(exc).__name__}: {exc}"
