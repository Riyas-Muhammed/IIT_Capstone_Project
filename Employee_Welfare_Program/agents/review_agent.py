import sys
import json
from fastmcp import Client
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

config_path = Path(__file__).parent.parent / "config" / "config.json"
with open(config_path, "r") as f:
    config = json.load(f)

sys.path.insert(0, str(Path.cwd()))
from prompts.reviewer_prompt import invoice_agent_prompt
from modules.llm import get_llm


async def mcp_tools(mcp_client: Client) -> list:
    """List tools from an already-open MCP client."""
    discovered = await mcp_client.list_tools()
    tools = []
    for tool in discovered:
        schema = getattr(tool, "input_schema", None)
        if schema is None:
            schema = tool.inputSchema
        tools.append({"type": "function", "function": {
            "name": tool.name,
            "description": tool.description or tool.name,
            "parameters": schema,
            "strict": False,
        }})
    return tools

async def get_invoice_status(file_path: str) -> str:
    from langchain_core.messages import SystemMessage, ToolMessage

    llm = get_llm()

    review_date = datetime.now()
    system_prompt = invoice_agent_prompt.format(file_path=file_path, review_date=review_date)
    async with Client("http://localhost:3000/mcp") as mcp:
        tools = await mcp_tools(mcp)
        llm_with_tools = llm.bind_tools(tools)

        messages = [SystemMessage(system_prompt)]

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
        # Formating the json response
        json_start = response.content.find("{")
        json_end = response.content.find("}") + 1
        json_string = response.content[json_start:json_end]
        output = json.loads(json_string)
    return output


if __name__ == "__main__":
    get_invoice_status()
    