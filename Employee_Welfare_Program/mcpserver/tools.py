
from fastmcp import Client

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