import json
import sys
import openpyxl
import pandas as pd
from pathlib import Path
from pypdf import PdfReader
from datetime import datetime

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

sys.path.insert(0, str(Path.cwd()))

from modules.loader import load_document
from modules.splitter import split_documents
from modules.embedder import build_or_update_vectorstore
from modules.retriever import get_retriever
from modules.utils import load_config

from fastmcp import FastMCP
mcp = FastMCP(name="EWP_MCP_Server")

@mcp.tool
def policy_context(user_prompt: str) -> str:
    """
    Search the Employee Welfare Program policy document and return the most
    relevant passages for the employee's question.

    Use for: program rules, eligibility criteria, covered and excluded expenses,
    reimbursement limits and procedures, points expiry, and any
    "is this allowed?" or "what is the limit?" questions.

    Do NOT use for: personal employee data, cart contents, product listings, or
    order history — those have dedicated tools.
    Args:
        user_prompt: The employee's question or topic to search the policy for.
    Returns:
    Relevant policy excerpts as a single string. Cite any section reference
    returned with the text in your answer.
    """
    config = load_config()
    doc_path = config["policy_path"]
    docs = load_document(doc_path)
    chunks = split_documents(docs)
    vectorstore = build_or_update_vectorstore(chunks, config)
    retriever = get_retriever(vectorstore, config)
    retrieved_docs = retriever.invoke(user_prompt)
    context = "\n\n".join([doc.page_content for doc in retrieved_docs])
    return context
    
@mcp.tool
def chat_history() -> list[dict] | None:
    """
    Return the employee's previous chat messages with the assistant.

    Use when: the employee refers to an earlier conversation
    ("as I mentioned before", "what did we discuss last time") that is not
    visible in the current context window.

    Do NOT call on every turn — only when prior context is explicitly needed.

    Returns:
    A list of message dicts with role and content keys.
    An empty list means no prior conversation was found; do not assume one
    exists.
    """
    config = load_config()
    try:
        memory_path = config["chat_history"]
        with open(memory_path, "r") as f:
            memmory = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        memmory = []
    return memmory

@mcp.tool
def order_history() -> pd.DataFrame:
    """
    Return the employee's previously placed welfare-program orders.
    Use for: questions about past orders — items ordered, quantities, order
    dates, points spent per order, delivery status, or order IDs.

    Do NOT use for: items currently in the cart (use cart_info) or browsing
    available products (use products_info).

    Returns:
    DataFrame where each row is one order line. Key columns include order
    date, product name, quantity, points spent, and order status. 
    """
    config = load_config()
    order_history = pd.read_excel(config["order_history"])
    return order_history

@mcp.tool
def products_info() -> pd.DataFrame:
    """
    Return the full Employee Welfare Program product catalog.

    Use for: browsing available products, checking point costs or prices,
    filtering by category, or verifying whether a specific item is offered
    in the program.

    Do NOT use for: items the employee has already ordered (use order_history)
    or items currently in the cart (use cart_info).

    Returns:
    DataFrame with one row per product. Key columns include product name,
    category, description, point cost / price, and availability status.
    """
    config = load_config()
    product_info = pd.read_excel(config["products_DB"])
    return product_info

@mcp.tool
def cart_info() -> list[dict] | None:
    """
    Return the items currently in the employee's active cart.

    Use for: questions about what is in the cart, total points that would be
    spent on checkout, or whether a specific item has been added.

    Returns:
    A list of cart-item dicts. An empty list confirms the cart is empty —
    report an empty cart only when this tool confirms it, not by assumption.
    This tool is read-only; it cannot add or remove items.
    """
    config = load_config()
    try:
        cart_path = config["cart_path"]
        with open(cart_path, "r") as f:
            cart = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        cart = []
    return cart

@mcp.tool
def employee_info() -> dict:
    """
    Return the profile and points summary for the currently signed-in employee.

    Use for: the employee's name, gender, annual points allocation, points
    already utilised, and remaining balance points available this year.

    Do NOT call this for policy rules — use policy_context for those.

    Returns:
    Dict with keys: Employee Name, Gender,
    Total points allocated for each employees during the year,
    Points utilised by this employee during the year,
    Balance points available for this employee for this year.
    """
    config = load_config()
    points = {
        "Employee Name": config["employee"],
        "Gender": config["gender"],
        "Total points allocated for each employees during the year": config["points_allocated"],
        "Points utilised by this employee during the year": config["points_utilised"],
        "Balance points available for this employee for this year": config["points_available"]
    }
    return points

@mcp.tool
def extract_pdf_text(pdf_path: str) -> str:
    """
    Read a reimbursement invoice PDF and return its full text content.

    Use for: extracting raw text from an employee-uploaded invoice PDF so
    the reimbursement agent can parse key fields — vendor name, invoice date,
    line items, amounts, taxes, and totals — before validating the claim.

    Do NOT use for: policy documents (use policy_context for those),
    non-PDF files, or any file that is not a reimbursement invoice.

    Args:
        pdf_path: Absolute path to the invoice PDF saved after the employee
                  uploads it. Must be a file path on disk — not a URL or a
                  file name alone.

    Returns:
        Raw text extracted from all pages of the PDF as a single string.
        May contain layout artifacts from the PDF formatting. Parse this
        text to identify the invoice fields required for reimbursement
        processing.

    """
    reader = PdfReader(pdf_path)
    text = ""
    for page in reader.pages:
        text += page.extract_text() or ""
    return text

@mcp.tool
def update_order_history(invoice_details: dict):
    """
    Append one reimbursement claim row to the Order History Excel file
    (Order_History.xlsx).

    THIS IS THE FIRST STEP IN THE TWO-STEP WRITE SEQUENCE.
    Always call this before update_points. If this succeeds, call
    update_points immediately after to deduct the approved amount from
    the employee's balance. Call it exactly once per approved transaction.

    Use for: recording an approved reimbursement claim in the order history
    after the invoice has been validated and approved.

    Do NOT use for:
    - Rejected, pending, or unapproved invoices.
    - Manual update requests from the employee in chat.
    - Product orders that are not reimbursement claims.

    Auto-populated by this tool — do NOT include this in invoice_details:
    - Date: set to the current timestamp automatically.

    Args:
        invoice_details: A dict with exactly these 9 keys — all required;
                         a missing or misspelled key raises a KeyError:

            "Product Name"       (str)       — name of the product or expense.
                                               Source: invoice via extract_pdf_text.
            "Description"        (str)       — brief description of the item.
                                               Source: invoice via extract_pdf_text.
            "Product Type"       (str)       — use "Voucher".
            "Category"           (str)       — use "Physical Wellbeing".
            "Sub Category"       (str)       — use "Membership".
            "Price"              (float)     — final invoice total.
                                               Source: invoice via extract_pdf_text.
            "Lifespan in Months" (int)       — lifespan in whole months from invoice.
                                               Use 0 if the invoice does not state one.
            "Delivery Date"      (str)       — invoice date in YYYY-MM-DD format
                                               (item already received; use invoice date).
                                               Source: invoice via extract_pdf_text.
            "Order Type"         (str)       — use "Claim".

    Returns:
        None. After a successful call, immediately invoke update_points
        to complete the transaction and update the employee's balance.

    """
    config = load_config()
    wb_path = config["order_history"]
    wb = openpyxl.load_workbook(wb_path)
    ws = wb.active
    new_row = [datetime.now().isoformat(),
            invoice_details["Product Name"],
            invoice_details["Description"],
            invoice_details["Product Type"],
            invoice_details["Category"],
            invoice_details["Sub Category"],
            invoice_details["Price"],
            invoice_details["Lifespan in Months"],
            invoice_details["Delivery Date"],
            invoice_details["Order Type"]]
    ws.append(new_row)
    wb.save(wb_path)

@mcp.tool
def update_points(points_utilised: int):
    """
    Deduct approved reimbursement points from the employee's balance and
    persist the updated totals to config.json.

    THIS IS THE SECOND STEP IN THE TWO-STEP WRITE SEQUENCE. It permanently modifies
    points_utilised and points_available. Call it exactly once per approved
    transaction and only after the order history file has been updated.

    Use for: finalising a reimbursement claim after the invoice has been
    approved and the order history record has been successfully written.

    Do NOT use for:
    - Rejected, pending, or unapproved invoices.
    - Speculative or "what if" point queries — use employee_info for those.
    - Manual point adjustment requests from the employee in chat.
    - Any step before the order history file has been updated.

    Before calling: use employee_info to confirm points_available is greater
    than or equal to the amount being deducted. Do not call if the deduction
    would result in a negative balance.

    Args:
        points_utilised: Points to deduct for THIS transaction only — not
                         the running total. This value is added on top of the
                         existing utilised amount already stored in config.json.
                         Must be a positive integer and must not exceed the
                         current points_available.

    Returns:
        None. To confirm the updated balance after the call, invoke
        employee_info and report the new points_available to the employee.
    """
    # Calculate the balance points
    config = load_config()
    allocated = int(config["points_allocated"])
    utilised = int(config["points_utilised"] + points_utilised)
    balance = allocated - utilised
    config["points_utilised"] = utilised
    config["points_available"] = balance

    config_path = Path.cwd() / "config" / "config.json"
    # Write the updated dictionary back to the file
    with open(config_path, "w", encoding="utf-8") as file:
        json.dump(config, file, indent=4)


if __name__=="__main__":
    mcp.run(transport="http", port=3000)
    # Commant: uv run python mcpserver/mcp_server.py