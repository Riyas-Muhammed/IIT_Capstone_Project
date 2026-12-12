import json
import openpyxl
from pathlib import Path
from datetime import datetime, timedelta

def load_config():
    config_path = Path(__file__).parent.parent / "config" / "config.json"
    with open(config_path, "r") as f:
        config = json.load(f)
    return config

def load_memmory():
    """Load the previous chat conversations saved in json file as memmory"""
    config = load_config()
    chat_history_path = Path(__file__).parent.parent / config["chat_history"]
    try:
        with open(chat_history_path, "r") as f:
            memmory = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        memmory = []
    return memmory

def update_chat_memmory(conversation: dict):
    """Save the chat conversations in json file"""
    config = load_config()
    chat_history_path = Path(__file__).parent.parent / config["chat_history"]
    memmory = load_memmory()
    memmory.append(conversation)
    with open(chat_history_path, "w") as f:
        json.dump(memmory, f, indent=4)

def clear_chat_history():
    """Clear all the conversations saved in the json file"""
    config = load_config()
    chat_history_path = Path(__file__).parent.parent / config["chat_history"]
    with open(chat_history_path, "w") as f:
        json.dump([], f, indent=4)

def update_order_history(product: dict, order_type: str) -> None:
    """Append a new order record to the Order History Excel workbook.
    Reads the workbook path from the config file, opens it, 
    writes a new row to the active sheet, and saves the file in-place.
    """
    config = load_config()
    wb_path = config["order_history"]
    wb = openpyxl.load_workbook(wb_path)
    ws = wb.active

    new_row = [datetime.now().isoformat(),
            product["Product Name"],
            product["Description"],
            product["Product Type"],
            product["Category"],
            product["Sub Category"],
            product["Price in INR"],
            product["Expiry"],
            (datetime.now() + timedelta(days=product["Delivery in Days"])).isoformat(),
            order_type,
            product["Image path"].strip()]

    ws.append(new_row)
    wb.save(wb_path)