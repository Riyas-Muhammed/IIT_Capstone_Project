import sys
from pathlib import Path
from fastmcp import Client

# Corporate proxy fix: must run before any import that triggers a network call (e.g. tiktoken).
# Tries truststore first (uses Windows cert store properly); falls back to disabling verification.
import ssl
import urllib3
try:
    import truststore
    truststore.inject_into_ssl()
except ImportError:
    ssl._create_default_https_context = ssl._create_unverified_context
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Forces to prioritize the Current Working Directory (CWD) when looking for modules or packages to import
sys.path.insert(0, str(Path.cwd()))
from modules.llm import get_llm
from prompts.chat_prompt import chat_agent_prompt
from mcpserver.tools import mcp_tools


async def get_response(query: str) -> str:
    """Invoke llm with mcp tools to get the response for user query"""
    from langchain_core.messages import SystemMessage, HumanMessage, ToolMessage

    llm = get_llm()

    async with Client("http://localhost:3000/mcp") as mcp:
        tools = await mcp_tools(mcp)
        llm_with_tools = llm.bind_tools(tools)

        messages = [SystemMessage(chat_agent_prompt), HumanMessage(query)]

        while True:
            response = await llm_with_tools.ainvoke(messages)
            messages.append(response)

            if not response.tool_calls:
                break

            for tool_call in response.tool_calls:
                result = await mcp.call_tool(tool_call["name"], tool_call["args"])
                content = result.content if hasattr(result, "content") else str(result)
                if isinstance(content, list):
                    content = " ".join(
                        part.text if hasattr(part, "text") else str(part)
                        for part in content
                    )
                messages.append(ToolMessage(
                    content=str(content),
                    tool_call_id=tool_call["id"],
                ))
                print(f"[Tool called] : {tool_call['name']}")
        print(response.content)
    return response.content
