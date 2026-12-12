# Employee Welfare Program (EWP)

An AI-assisted web application that lets employees browse a points-based benefits marketplace, raise expense reimbursement claims via AI-reviewed PDF invoices, and query a conversational assistant for policy and benefit information.

> **IIT Capstone Project** — built with Python, Streamlit, LangChain, FastMCP, FAISS, and an OpenAI-compatible LLM, Ollama Local models.

---

## Table of Contents

- [Features](#features)
- [Architecture Overview](#architecture-overview)
- [Technology Stack](#technology-stack)
- [Project Structure](#project-structure)
- [Prerequisites](#prerequisites)
- [Setup & Installation](#setup--installation)
- [Configuration](#configuration)
- [Running the Application](#running-the-application)
- [Application Pages](#application-pages)
- [MCP Server Tools](#mcp-server-tools)
- [Data Files](#data-files)
- [Optional: REST API](#optional-rest-api)
- [Sample Invoices for Testing](#sample-invoices-for-testing)

---

## Features

| Feature | Description |
|---|---|
| 🏠 **Dashboard** | Visualise allocated vs. utilised welfare points (donut + monthly bar chart) |
| 🛒 **Marketplace** | Browse product catalog, add to cart, and buy using welfare points |
| 🧾 **Reimbursement** | Upload a PDF invoice; an autonomous AI agent validates and approves or rejects it |
| 💬 **Chat Assistant** | Conversational Q&A bot for policy queries, product questions, and account info |
| 📦 **Order History** | View all past purchases and approved reimbursement claims |
| 🛍️ **Cart** | Review and checkout saved items |

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────┐
│                    Streamlit Web App                     │
│   Dashboard │ Marketplace │ Reimburse │ Chat │ Orders   │
└────────────────────────┬────────────────────────────────┘
                         │  calls
          ┌──────────────┴──────────────┐
          │                             │
   ┌──────▼──────┐              ┌───────▼───────┐
   │ Chat Agent  │              │ Review Agent  │
   │ (Q&A bot)   │              │ (invoice AI)  │
   └──────┬──────┘              └───────┬───────┘
          │                             │
          └──────────┬──────────────────┘
                     │  MCP tool calls (HTTP)
            ┌────────▼────────┐
            │   FastMCP       │
            │   Server :3000  │
            │  (9 tools)      │
            └────────┬────────┘
                     │  reads / writes
        ┌────────────┼────────────┐
        │            │            │
  config.json  Order_History  FAISS Index
                  .xlsx       (Policy RAG)
```

Both AI agents use a **tool-calling loop**: they bind MCP tools to the LLM and iterate until the model returns a response with no pending tool calls.

---

## Technology Stack

| Layer | Technology | Version |
|---|---|---|
| Web UI | Streamlit | 1.66 |
| LLM (primary) | OpenAI-compatible API via LangChain | — |
| LLM (alternative) | Ollama (local) | — |
| MCP Server | FastMCP | 4.2.5 |
| Vector Store | FAISS (LangChain community) | 1.15.1 |
| Embeddings | OpenAI `text-embedding-3-small` | — |
| Document Parsing | pypdf, python-docx, beautifulsoup4 | — |
| Data Processing | pandas, openpyxl | — |
| Visualisations | Plotly | — |
| REST API (dev) | FastAPI + uvicorn | — |
| Frameworks | LangChain Core | 1.4.8 |

---

## Project Structure

```
Employee_Welfare_Program/
│
├── app/                    # Streamlit pages
│   ├── app.py              #   Entry point + page router + chat bot UI
│   ├── dashboard.py        #   Points charts
│   ├── marketplace.py      #   Product grid and purchase flow
│   ├── reimburse.py        #   Invoice upload and AI review UI
│   ├── cart.py             #   Cart view and checkout
│   └── orders.py           #   Order history display
│
├── agents/                 # AI agent logic
│   ├── chat_agent.py       #   Chat Q&A agent
│   └── review_agent.py     #   Autonomous invoice review agent
│
├── mcpserver/              # FastMCP server
│   ├── mcp_server.py       #   9-tool MCP server (HTTP, port 3000)
│   └── tools.py            #   MCP tool discovery helper for agents
│
├── modules/                # Shared LLM/RAG utilities
│   ├── llm.py              #   LLM and embedding model factory
│   ├── loader.py           #   Multi-format document loader
│   ├── splitter.py         #   Text chunking (RecursiveCharacterTextSplitter)
│   ├── embedder.py         #   FAISS vector store builder
│   ├── retriever.py        #   Similarity search retriever
│   └── utils.py            #   Order history writer (marketplace purchases)
│
├── prompts/                # System prompt strings
│   ├── chat_prompt.py      #   Chat agent system prompt
│   └── reviewer_prompt.py  #   Invoice review agent system prompt
│
├── config/
│   ├── config.json         #   App config + employee identity + points balance
│   └── .env                #   LLM API credentials (API_KEY, BASE_URL)
│
├── data/                   # Application data
│   ├── Policy.docx         #   EWP policy document (RAG source)
│   ├── Products_DB.xlsx    #   Product catalog
│   ├── Order_History.xlsx  #   All orders and approved claims
│   ├── cart.json           #   Current cart contents
│   └── chat_history.json   #   Persistent chat history
│
├── vectorstores/
│   └── openai_faiss_index/ #   Persisted FAISS index (auto-created on first run)
│
├── products/               # Product images (image1.jpg … image25.jpg)
├── samples/                # Sample PDF invoices for testing
├── swagger.py              # Optional FastAPI REST interface
└── requirements.txt
```

---

## Prerequisites

- Python 3.10+
- [`uv`](https://docs.astral.sh/uv/) (recommended) **or** `pip`
- Access to an OpenAI-compatible LLM API **or** a locally running [Ollama](https://ollama.ai/) instance

---

## Setup & Installation

### 1. Clone the repository

```bash
git clone <repo-url>
cd Employee_Welfare_Program
```

### 2. Create and activate a virtual environment

```bash
# Using uv (recommended)
uv venv
source .venv/bin/activate        # Linux / macOS
.venv\Scripts\activate           # Windows

# Or using pip
python -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
uv pip install -r requirements.txt
# or
pip install -r requirements.txt
```

---

## Configuration

### `config/config.json`

Controls the LLM provider, model names, retriever settings, file paths, and the employee profile. Edit this file to change the active employee or their points balance.

```json
{
  "provider": "openai",           // "openai" | "ollama"
  "openai": {
    "llm_model": "openai_gpt4o_mini",
    "embed_model": "openai_text_embedding_3_small"
  },
  "ollama": {
    "llm_model": "qwen2.5:7b",
    "embed_model": "nomic-embed-text"
  },
  "retriever": { "top_k": 1 },
  "points_allocated": 25000,
  "points_utilised": 3500,
  "points_available": 21500,
  "employee": "Muhammed Riyas",
  "gender": "Male"
}
```

> ⚠️ `points_utilised` and `points_available` are mutated in place each time an approved transaction occurs. Back up this file if you need to reset state.

### `config/.env`

```dotenv
API_KEY=<your-llm-api-key>
BASE_URL=<openai-compatible-base-url>
```

For **Ollama**, the `BASE_URL` is not required — just set `"provider": "ollama"` in `config.json`.

---

## Running the Application

The application requires **two processes** running concurrently: the MCP server and the Streamlit app.

### Step 1 — Start the MCP Server

```bash
uv run python mcpserver/mcp_server.py
# Server starts on http://localhost:3000/mcp
```

Keep this terminal open.

### Step 2 — Start the Streamlit App

In a second terminal:

```bash
streamlit run app/app.py
# Opens http://localhost:8501 in your browser
```

---

## Application Pages

### 🏠 Dashboard
Displays two Plotly charts built from live data:
- **Donut chart** — points allocated vs. utilised vs. available.
- **Bar chart** — monthly points spend aggregated from `Order_History.xlsx`.

### 🛒 Marketplace
- 3-column product grid loaded from `Products_DB.xlsx`.
- **Add to Cart** saves the item to `cart.json`.
- **Buy Now** opens a confirmation dialog, checks points availability, deducts points, and records the order.

### 🧾 Reimburse
- Upload a PDF invoice (max 10 MB).
- A visual **claim status tracker** shows: Draft → Submitted → Under Review → Approved → Paid (or Rejected).
- Clicking **Submit** triggers the [Invoice Review Agent](AGENT.md#invoice-review-agent) which autonomously validates the invoice against six policy rules.
- Approved claims deduct points and appear in Order History.

### 💬 Chat Bot
- Conversational assistant powered by the [Chat Agent](AGENT.md#chat-agent).
- Persistent chat history stored in `chat_history.json`.
- **Clear Chat** button resets history.

### 📦 Order History
- Reverse-chronological card view of all purchases and approved reimbursements.
- Shows product image, order date, name, type hierarchy, and description.

### 🛍️ Cart
- Lists items saved from the marketplace.
- Each item has **Delete** (removes from cart) and **Buy** (checkout and deduct points) buttons.

---

## MCP Server Tools

The FastMCP server (`mcpserver/mcp_server.py`) exposes 9 tools over HTTP at `http://localhost:3000/mcp`. Both agents discover and call these tools dynamically.

| Tool | Access | Description |
|---|---|---|
| `policy_context(user_prompt)` | Read | RAG over `Policy.docx` — returns top-k relevant chunks via FAISS similarity search |
| `employee_info()` | Read | Returns employee name, gender, and current points from `config.json` |
| `products_info()` | Read | Returns full product catalog from `Products_DB.xlsx` |
| `cart_info()` | Read | Returns current cart contents from `cart.json` |
| `order_history()` | Read | Returns all past orders from `Order_History.xlsx` |
| `chat_history()` | Read | Returns full conversation history from `chat_history.json` |
| `extract_pdf_text(pdf_path)` | Read | Extracts full text from a PDF file using pypdf |
| `update_order_history(invoice_details)` | **Write** | Appends a reimbursement row to `Order_History.xlsx` |
| `update_points(points_utilised)` | **Write** | Deducts points in `config.json` (updates `points_utilised` + `points_available`) |

---

## Data Files

| File | Description |
|---|---|
| `data/Policy.docx` | Full EWP policy document (~3.6 MB). Source for all policy RAG queries. |
| `data/Products_DB.xlsx` | Product catalog: name, category, sub-category, type, price (INR), description, image path, delivery days, expiry. |
| `data/Order_History.xlsx` | All marketplace purchases and approved reimbursement claims. Appended to by both the marketplace and review agent flows. |
| `data/cart.json` | Current shopping cart (list of product dicts). Mutated by marketplace and cart pages. |
| `data/chat_history.json` | Persistent chat message log (role / content / datetime). |

---

## Optional: REST API

A FastAPI development interface is available at `swagger.py`:

```bash
uvicorn swagger:app --reload
# Opens http://localhost:8000/docs
```

Endpoints:

| Method | Path | Description |
|---|---|---|
| `GET` | `/home` | Health check |
| `GET` | `/chat?message=...` | Chat agent response |
| `GET` | `/employee_info` | Employee info from MCP |
| `POST` | `/reimbursment` | File upload stub |
| `POST` | `/readinvoice` | Extract text from uploaded PDF |

> Note: the MCP server must be running for `/chat` and `/employee_info` to work.

---

## Sample Invoices for Testing

Three sample PDFs are included in `samples/` to test the reimbursement flow:

| File | Use Case |
|---|---|
| `FitPro_Gym_Sample_Invoice_Riyas.pdf` | ✅ Should be **approved** — name matches config |
| `FitPro_Gym_Sample_Invoice.pdf` | ❌ Should be **rejected** — employee name mismatch |
| `Golden_Gym_Sample_Invoice.pdf` | ❌ Should be **rejected** — employee name mismatch |

---

## Notes

- The application is a **single-user demo**. Employee identity and points are stored directly in `config.json`, not a database.
- The MCP server must be **started manually** before launching the Streamlit app. There is no auto-start mechanism.
- On **Windows in a corporate network** (e.g. Novo Nordisk), the app includes a `truststore` injection to handle enterprise SSL certificate stores. No manual certificate configuration is needed.
- The FAISS vector index is rebuilt/updated on every `policy_context` MCP tool call. The index is persisted at `vectorstores/openai_faiss_index/` between calls.
