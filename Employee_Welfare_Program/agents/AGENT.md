# AGENT.md — AI Agent Reference

This document describes the AI agents in the Employee Welfare Program (EWP), how they work, what tools they use, how to extend them, and how to run them in isolation for testing.

---

## Table of Contents

- [Overview](#overview)
- [Agent Loop Pattern](#agent-loop-pattern)
- [MCP Tool Layer](#mcp-tool-layer)
- [Chat Agent](#chat-agent)
- [Invoice Review Agent](#invoice-review-agent)
- [Prompts](#prompts)
- [LLM Configuration](#llm-configuration)
- [Running Agents Standalone](#running-agents-standalone)
- [Extending the System](#extending-the-system)
- [Troubleshooting](#troubleshooting)

---

## Overview

EWP contains two AI agents:

| Agent | File | Entry Point | Purpose |
|---|---|---|---|
| **Chat Agent** | `agents/chat_agent.py` | `async get_response(query)` | Conversational Q&A for policy, products, cart, and account queries |
| **Invoice Review Agent** | `agents/review_agent.py` | `async get_invoice_status(file_path)` | Autonomous 6-rule validation of a PDF expense claim |

Both agents:
- Share the same **tool-calling loop** pattern (see below)
- Communicate with the **FastMCP server** (`http://localhost:3000/mcp`) for all data access
- Use the same **LLM factory** (`modules/llm.py`) and respect the `config/config.json` provider setting
- Require the MCP server to be running before they are invoked

---

## Agent Loop Pattern

Neither agent uses LangGraph. Both implement a plain async tool-calling loop using LangChain message objects:

```python
# Pseudocode — both agents follow this same structure
messages = [SystemMessage(prompt), HumanMessage(user_input)]

async with Client(MCP_SERVER_URL) as client:
    tools = await mcp_tools(client)          # Discover tools from MCP server
    llm_with_tools = llm.bind_tools(tools)   # Bind tool schemas to the LLM

    while True:
        response = await llm_with_tools.ainvoke(messages)
        messages.append(response)

        if not response.tool_calls:
            break                            # No more tools needed → final answer

        for tool_call in response.tool_calls:
            result = await client.call_tool(tool_call["name"], tool_call["args"])
            messages.append(ToolMessage(result, tool_call_id=tool_call["id"]))

return response.content
```

**Key properties:**
- The loop runs until the LLM produces a response with zero `tool_calls`.
- All tool execution happens on the MCP server — the agent itself only holds the conversation state.
- The MCP client connection is opened fresh on each `get_response` / `get_invoice_status` call.

---

## MCP Tool Layer

Tool discovery is handled by `mcpserver/tools.py`:

```python
async def mcp_tools(mcp_client: Client) -> list
```

This calls `mcp_client.list_tools()` and converts each tool's JSON schema into a LangChain-compatible function-schema dict for `llm.bind_tools()`. Both agents call this helper at the start of each invocation.

The MCP server exposes the following tools. Agents can call any of them; the LLM decides which ones are relevant for the task at hand.

| Tool | Type | Used by |
|---|---|---|
| `policy_context(user_prompt)` | Read / RAG | Chat Agent, Review Agent |
| `employee_info()` | Read | Chat Agent, Review Agent |
| `products_info()` | Read | Chat Agent |
| `cart_info()` | Read | Chat Agent |
| `order_history()` | Read | Chat Agent, Review Agent |
| `chat_history()` | Read | Chat Agent |
| `extract_pdf_text(pdf_path)` | Read | Review Agent |
| `update_order_history(invoice_details)` | **Write** | Review Agent (on approval) |
| `update_points(points_utilised)` | **Write** | Review Agent (on approval) |

> ⚠️ `update_order_history` and `update_points` are **write tools** — they mutate `Order_History.xlsx` and `config.json`. The Review Agent calls them only after deciding to approve a claim; the Chat Agent never calls them.

---

## Chat Agent

**File:** [agents/chat_agent.py](agents/chat_agent.py)

### Purpose

A general-purpose conversational assistant. Employees can ask questions like:

- *"What wellness benefits are available?"*
- *"How many points do I have left?"*
- *"What is my claim history?"*
- *"Is physiotherapy covered under the policy?"*

### Entry Point

```python
async def get_response(query: str) -> str
```

Returns the LLM's final text response.

### Chat History (managed outside the agent)

The Streamlit app manages persistence separately from the agent loop:

| Function | Description |
|---|---|
| `load_chat_history()` | Reads `data/chat_history.json` and loads messages into `st.session_state` |
| `update_chat_memmory(conversation: dict)` | Appends `{"role": ..., "content": ..., "datetime": ...}` to the JSON file |
| `clear_chat_hisrory()` | Truncates the JSON file to `[]` |

> Note: chat history is **not** injected into the agent's message context. The LLM can retrieve it via the `chat_history()` MCP tool if the query requires it.

### System Prompt

Defined in `prompts/chat_prompt.py` → `chat_agent_prompt`. The prompt instructs the agent to:
- Act as a helpful EWP assistant for employees
- Use MCP tools to fetch live data before answering
- Never make up policy details — always retrieve from `policy_context`

---

## Invoice Review Agent

**File:** [agents/review_agent.py](agents/review_agent.py)

### Purpose

An **autonomous** agent that validates an uploaded PDF expense claim without any user interaction mid-flow. It follows a deterministic 6-rule checklist and returns a structured verdict.

### Entry Point

```python
async def get_invoice_status(file_path: str) -> dict
```

**Returns:**
```python
{
    "Status": "Approved" | "Rejected",
    "Comment": "<rejection reason or empty string>"
}
```

### Validation Rules

The agent enforces these rules in order (enforced by the LLM via the system prompt, not hard-coded logic):

| # | Rule | MCP Tool Used |
|---|---|---|
| 1 | Employee name on invoice must match the signed-in employee | `employee_info()` + `extract_pdf_text()` |
| 2 | Invoice year must match the current year | `extract_pdf_text()` (date parsed by LLM) |
| 3 | Invoice number must be present and readable | `extract_pdf_text()` |
| 4 | Item/service must be eligible per the EWP policy document | `policy_context()` |
| 5 | No duplicate claim — same invoice must not already exist in order history | `order_history()` |
| 6 | Amount must be positive, in INR, and within the employee's available points | `employee_info()` |

If **all six rules pass**, the agent calls `update_order_history()` then `update_points()` before returning `"Approved"`.

If **any rule fails**, the agent returns `"Rejected"` with a human-readable explanation in `"Comment"` and calls no write tools.

### System Prompt

Defined in `prompts/reviewer_prompt.py` → `invoice_agent_prompt`. The prompt is a **formatted string** — it receives `file_path` and `review_date` at runtime:

```python
invoice_agent_prompt.format(file_path=file_path, review_date=date.today())
```

The prompt instructs the agent to:
- Run all 6 checks before deciding
- Return a **JSON object** with `Status` and `Comment` keys only
- Call write tools only on approval, and in the correct order (`update_order_history` before `update_points`)
- Never approve a claim if any single rule fails

---

## Prompts

| File | Variable | Used by |
|---|---|---|
| `prompts/chat_prompt.py` | `chat_agent_prompt` | Chat Agent (static string) |
| `prompts/reviewer_prompt.py` | `invoice_agent_prompt` | Review Agent (formatted with `file_path`, `review_date`) |

To modify agent behaviour, edit the corresponding prompt file. No code changes are needed unless you are adding new tools or changing the response format.

**Tips for prompt changes:**
- Keep the JSON output instruction in `reviewer_prompt.py` — the Streamlit UI parses `Status` and `Comment` keys.
- If you add a new MCP tool, describe it in both prompts so the LLM knows when to use it.
- Stricter language in `reviewer_prompt.py` (e.g., *"You must call policy_context before deciding"*) reduces the chance of the LLM skipping validation steps.

---

## LLM Configuration

Both agents use the same factory:

**File:** [modules/llm.py](modules/llm.py)

```python
from modules.llm import get_llm
llm = get_llm()
```

The factory reads `config/config.json` → `"provider"` and returns either:

| Provider | Class | Config keys |
|---|---|---|
| `"openai"` | `ChatOpenAI` | `openai.llm_model`, `API_KEY`, `BASE_URL` from `.env` |
| `"ollama"` | `ChatOllama` | `ollama.llm_model` |

To switch providers, change `"provider"` in `config.json`:
```json
{ "provider": "ollama" }
```

**Embedding model** (used by the `policy_context` MCP tool only):
```python
from modules.llm import get_embedding_model
embedder = get_embedding_model(provider="openai")
```
Currently only the `"openai"` provider is supported for embeddings.

---

## Running Agents Standalone

Both agents can be called directly from Python for testing, as long as the MCP server is already running.

### Test Chat Agent

```python
import asyncio
from agents.chat_agent import get_response

result = asyncio.run(get_response("What gym-related benefits are covered?"))
print(result)
```

### Test Review Agent

```python
import asyncio
from agents.review_agent import get_invoice_status

result = asyncio.run(get_invoice_status("samples/FitPro_Gym_Sample_Invoice_Riyas.pdf"))
print(result)
# Expected: {"Status": "Approved", "Comment": ""}
```

Sample PDFs for testing are in `samples/`:

| File | Expected Result |
|---|---|
| `FitPro_Gym_Sample_Invoice_Riyas.pdf` | ✅ Approved |
| `FitPro_Gym_Sample_Invoice.pdf` | ❌ Rejected (name mismatch) |
| `Golden_Gym_Sample_Invoice.pdf` | ❌ Rejected (name mismatch) |

---

## Extending the System

### Adding a New MCP Tool

1. Define the tool function in `mcpserver/mcp_server.py` with the `@mcp.tool()` decorator.
2. The tool is automatically discovered by both agents on the next call — no changes needed in `agents/` or `mcpserver/tools.py`.
3. Update the system prompt(s) to describe when the LLM should use the new tool.

```python
# Example: add a tool to fetch HR contact info
@mcp.tool()
def hr_contact() -> dict:
    """Returns the HR contact details for the EWP programme."""
    return {"email": "hr@example.com", "phone": "+91-..."}
```

### Adding a New Agent

1. Create `agents/my_agent.py`.
2. Copy the tool-calling loop pattern from either existing agent.
3. Create a system prompt in `prompts/my_prompt.py`.
4. The agent can reuse the same MCP server and all 9 existing tools.

```python
# agents/my_agent.py
from fastmcp import Client
from modules.llm import get_llm
from mcpserver.tools import mcp_tools
from prompts.my_prompt import my_agent_prompt
from langchain_core.messages import SystemMessage, HumanMessage, ToolMessage

MCP_SERVER_URL = "http://localhost:3000/mcp"

async def run_my_agent(input: str) -> str:
    llm = get_llm()
    messages = [SystemMessage(my_agent_prompt), HumanMessage(input)]

    async with Client(MCP_SERVER_URL) as client:
        tools = await mcp_tools(client)
        llm_with_tools = llm.bind_tools(tools)

        while True:
            response = await llm_with_tools.ainvoke(messages)
            messages.append(response)
            if not response.tool_calls:
                break
            for tc in response.tool_calls:
                result = await client.call_tool(tc["name"], tc["args"])
                messages.append(ToolMessage(str(result), tool_call_id=tc["id"]))

    return response.content
```

### Switching to LangGraph

LangGraph is listed in `requirements.txt`. To replace the manual loop with a LangGraph `ToolNode`-based graph:

1. Define a `StateGraph` with a single `agent` node and a `tools` node.
2. Use `ToolNode` from `langgraph.prebuilt` to handle tool execution.
3. Connect edges: `agent → tools → agent` (loop), with a conditional edge to `END` when `tool_calls` is empty.
4. The MCP tools discovered via `mcp_tools()` can be passed to `ToolNode` directly.

---

## Troubleshooting

### `Connection refused` / `httpx.ConnectError`
The MCP server is not running. Start it first:
```bash
uv run python mcpserver/mcp_server.py
```

### `SSL certificate verify failed` (Windows / corporate network)
The app includes a `truststore` injection block in both `chat_agent.py` and `mcp_server.py`. If this still fails, try:
```bash
pip install truststore
```
Or set `REQUESTS_CA_BUNDLE` to your corporate CA bundle path.

### Review Agent returns unexpected `Rejected`
- Check that the employee name in the PDF exactly matches `config.json` → `"employee"`.
- Verify the invoice year matches the current year.
- Check `data/Order_History.xlsx` for a duplicate claim with the same invoice number.
- Increase LLM verbosity by printing `messages` after each loop iteration.

### Chat Agent gives outdated or wrong policy information
- The `policy_context` tool rebuilds the FAISS index on every call. If `data/Policy.docx` has been updated, the new content is used automatically.
- If answers are still wrong, check `retriever.top_k` in `config.json` — increasing it returns more context chunks per query.

### Points not deducting after an approved claim
The Review Agent calls `update_order_history` **then** `update_points` only if the LLM decides to approve. If points did not update:
1. Check the agent's returned `Status` — it must be `"Approved"`.
2. Verify the MCP server is running and both write tools are registered (`uv run python mcpserver/mcp_server.py` output should list all 9 tools).
3. Check `config.json` directly — if `points_available` is unchanged, the write tool was not called.
