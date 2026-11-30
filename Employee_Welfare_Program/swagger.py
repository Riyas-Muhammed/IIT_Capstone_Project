import os
import sys
import uuid
import pandas as pd
from pathlib import Path
from fastapi import FastAPI, UploadFile, File
from fastapi.responses import FileResponse


sys.path.insert(0, str(Path.cwd()))
from agents.chat_agent import get_response
from mcpserver.mcp_server import employee_info, extract_pdf_text

app = FastAPI(
    title="Employee Welfare Program",
    version="1.0"
)

#  Command: uvicorn swagger:app --reload

@app.get("/home")
def testing():
    return{"message": "App is running"}

@app.post("/reimbursment")
def evaluate_file(file: UploadFile= File(...)):
    allowed_extensions = [".pdf"]
    file_ext = os.path.splitext(file.filename)[1].lower()
    if file_ext not in allowed_extensions:
        return {"error": "Please upload a pdf file"}    
    return {"message": "File uploaded succesfully"}

@app.get("/chat")
def chat_agent(message:str)->str:
    return get_response(message)

@app.get("/employee_info")
def emp_info()->dict:
    return employee_info()

@app.post("/readinvoice")
def read_invoice(file: UploadFile= File(...)) -> str:
    filepath = Path(__file__).parent / "samples" / file.filename
    return extract_pdf_text(filepath)