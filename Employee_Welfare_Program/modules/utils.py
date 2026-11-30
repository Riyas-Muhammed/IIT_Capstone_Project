import json
import openpyxl
from pathlib import Path
from datetime import datetime, timedelta


config_path = Path(__file__).parent.parent / "config" / "config.json"
with open(config_path, "r") as f:
    config = json.load(f)


def update_order_history(product, order_type):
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