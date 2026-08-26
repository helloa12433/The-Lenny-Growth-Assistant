import abc
import json
import httpx
from typing import List, Dict, Any, Tuple
from app.core.config import settings
from app.agent.types import AgentMessage, ToolCall

class ModelProvider(abc.ABC):
    @abc.abstractmethod
    def generate(self, messages: List[AgentMessage], system: str, tools: List[Dict[str, Any]]) -> AgentMessage:
        pass

class AnthropicProvider(ModelProvider):
    def __init__(self):
        import anthropic
        if not settings.ANTHROPIC_API_KEY:
            raise ValueError("ANTHROPIC_API_KEY is required for AnthropicProvider")
        self.client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
        self.model = "claude-3-haiku-20240307"

    def generate(self, messages: List[AgentMessage], system: str, tools: List[Dict[str, Any]]) -> AgentMessage:
        anthropic_messages = []
        for msg in messages:
            if msg.role == "user":
                anthropic_messages.append({"role": "user", "content": msg.content})
            elif msg.role == "assistant":
                if msg.tool_calls:
                    content = []
                    if msg.content:
                        content.append({"type": "text", "text": msg.content})
                    for tc in msg.tool_calls:
                        content.append({
                            "type": "tool_use",
                            "id": tc.id,
                            "name": tc.name,
                            "input": tc.arguments
                        })
                    anthropic_messages.append({"role": "assistant", "content": content})
                else:
                    anthropic_messages.append({"role": "assistant", "content": msg.content})
            elif msg.role == "tool":
                anthropic_messages.append({
                    "role": "user", 
                    "content": [{
                        "type": "tool_result",
                        "tool_use_id": msg.tool_call_id,
                        "content": msg.content
                    }]
                })

        anthropic_tools = []
        for t in tools:
            anthropic_tools.append({
                "name": t["function"]["name"],
                "description": t["function"]["description"],
                "input_schema": t["function"]["parameters"]
            })

        response = self.client.messages.create(
            model=self.model,
            system=system,
            messages=anthropic_messages,
            tools=anthropic_tools,
            max_tokens=1024
        )

        tool_calls = []
        content = ""
        for block in response.content:
            if block.type == "text":
                content += block.text
            elif block.type == "tool_use":
                tool_calls.append(ToolCall(id=block.id, name=block.name, arguments=block.input))

        return AgentMessage(
            role="assistant",
            content=content,
            tool_calls=tool_calls if tool_calls else None
        )

class OllamaProvider(ModelProvider):
    def __init__(self):
        self.base_url = settings.OLLAMA_BASE_URL
        self.model = settings.OLLAMA_MODEL
        self.client = httpx.Client(timeout=600.0)

    def generate(self, messages: List[AgentMessage], system: str, tools: List[Dict[str, Any]]) -> AgentMessage:
        ollama_messages = [{"role": "system", "content": system}]
        for msg in messages:
            if msg.role == "user":
                ollama_messages.append({"role": "user", "content": msg.content})
            elif msg.role == "assistant":
                m = {"role": "assistant", "content": msg.content}
                if msg.tool_calls:
                    m["tool_calls"] = [{
                        "type": "function",
                        "function": {
                            "name": tc.name,
                            "arguments": tc.arguments
                        }
                    } for tc in msg.tool_calls]
                ollama_messages.append(m)
            elif msg.role == "tool":
                ollama_messages.append({
                    "role": "tool",
                    "content": msg.content,
                    "name": msg.name
                })

        payload = {
            "model": self.model,
            "messages": ollama_messages,
            "tools": [{"type": "function", "function": t["function"]} for t in tools],
            "stream": False,
            "keep_alive": "5m"
        }

        response = self.client.post(f"{self.base_url}/api/chat", json=payload)
        response.raise_for_status()
        data = response.json()
        
        msg_data = data.get("message", {})
        
        tool_calls = []
        if "tool_calls" in msg_data:
            import uuid
            for tc in msg_data["tool_calls"]:
                tc_id = str(uuid.uuid4())
                args = tc["function"]["arguments"]
                if isinstance(args, str):
                    try:
                        args = json.loads(args)
                    except:
                        args = {}
                tool_calls.append(ToolCall(
                    id=tc_id,
                    name=tc["function"]["name"],
                    arguments=args
                ))

        content_str = msg_data.get("content", "")
        if not tool_calls and ("{" in content_str or "search_knowledge" in content_str or "generate_ship30_essay" in content_str or "generate_artifact" in content_str):
            import re
            json_match = re.search(r'\{.*"(?:name|function)".*', content_str, re.DOTALL)
            if json_match:
                raw_json = json_match.group(0)
                tc_data = None
                # Try parsing raw JSON, fixing missing braces if needed
                for try_json in [raw_json, raw_json + "}", raw_json + "}}", raw_json + "}}}"]:
                    try:
                        tc_data = json.loads(try_json)
                        break
                    except Exception:
                        pass
                
                fn_name = None
                fn_args = {}
                if tc_data and isinstance(tc_data, dict):
                    fn_name = tc_data.get("name")
                    if not fn_name and "function" in tc_data:
                        fn_name = tc_data["function"].get("name")
                    
                    fn_args = tc_data.get("arguments") or tc_data.get("parameters")
                    if not fn_args and "function" in tc_data:
                        fn_args = tc_data["function"].get("arguments") or tc_data["function"].get("parameters")
                else:
                    # Regex fallback if JSON parsing fails completely
                    if "search_knowledge" in content_str:
                        fn_name = "search_knowledge"
                    elif "generate_ship30_essay" in content_str:
                        fn_name = "generate_ship30_essay"
                    elif "generate_artifact" in content_str:
                        fn_name = "generate_artifact"
                    
                    q_match = re.search(r'"query"\s*:\s*"([^"]+)"', content_str)
                    if q_match:
                        fn_args = {"query": q_match.group(1)}

                if fn_args is None or not isinstance(fn_args, dict):
                    fn_args = {}

                if isinstance(fn_args, str):
                    try:
                        fn_args = json.loads(fn_args)
                    except Exception:
                        fn_args = {}

                if fn_name == "search_knowledge" and not fn_args.get("query"):
                    for m in reversed(messages):
                        if m.role == "user":
                            fn_args["query"] = m.content
                            break
                elif fn_name == "generate_ship30_essay" and not fn_args.get("topic"):
                    for m in reversed(messages):
                        if m.role == "user":
                            fn_args["topic"] = m.content
                            break
                elif fn_name == "generate_artifact" and not fn_args.get("content"):
                    for m in reversed(messages):
                        if m.role == "user":
                            fn_args["content"] = m.content
                            break
                    if not fn_args.get("artifact_type"):
                        fn_args["artifact_type"] = "html"
                    if not fn_args.get("title"):
                        fn_args["title"] = "Generated Artifact"

                if fn_name:
                    import uuid
                    tool_calls.append(ToolCall(
                        id=str(uuid.uuid4()),
                        name=fn_name,
                        arguments=fn_args
                    ))
                    content_str = ""

        # Ensure no residual raw JSON tool calls are returned to the user if tool_calls were parsed
        if tool_calls:
            content_str = ""

        
        return AgentMessage(
            role="assistant",
            content=content_str,
            tool_calls=tool_calls if tool_calls else None
        )

def get_provider() -> ModelProvider:
    provider = settings.MODEL_PROVIDER.lower()
    if provider == "anthropic":
        return AnthropicProvider()
    return OllamaProvider()
