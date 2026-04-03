from fastapi import FastAPI, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
import shutil
import os
import pytesseract
from PIL import Image
import re

# Tesseract path
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

app = FastAPI()

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

invoices_db = []


@app.get("/")
def home():
    return {"message": "Invoice AI is running 🚀"}


# 🔥 Vendor extraction
def extract_vendor(text):
    lines = text.split("\n")

    for line in lines[:10]:
        line = line.strip()
        line = re.sub(r'Invoice.*', '', line)

        match = re.search(r'([A-Z][A-Za-z\s]+(Solutions|Tech|Services))', line)
        if match:
            return match.group(1).strip()

    return "Unknown"


# 🔥 Total extraction (last TOTAL)
def extract_total(text):
    text = text.replace(",", "").upper()

    matches = list(re.finditer(r'TOTAL[^0-9]{0,10}([\d]+\.?\d*)', text))

    if not matches:
        return None

    last_match = matches[-1]
    value = float(last_match.group(1))

    if 100 < value < 1000000:
        return str(value)

    return None


# 🔥 Data extraction
def extract_data(text):
    data = {}

    data["vendor_name"] = extract_vendor(text)

    match = re.search(r'Invoice No[:\s]+([\w-]+)', text)
    data["invoice_number"] = match.group(1) if match else None

    match = re.search(r'Invoice Date[:\s]+(.+)', text)
    data["invoice_date"] = match.group(1).strip() if match else None

    data["total_amount"] = extract_total(text)

    data["currency"] = "INR"

    data["confidence"] = "High" if data["total_amount"] else "Medium"

    return data


@app.post("/upload")
async def upload_file(file: UploadFile = File(...)):
    file_path = os.path.join(UPLOAD_DIR, file.filename)

    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    try:
        image = Image.open(file_path)
        text = pytesseract.image_to_string(image)
    except Exception as e:
        return {"error": str(e)}

    structured_data = extract_data(text)
    invoices_db.append(structured_data)

    return {
        "filename": file.filename,
        "structured_data": structured_data
    }


# 📊 Analytics
@app.get("/analytics")
def analytics():
    total_invoices = len(invoices_db)

    total_spend = 0
    vendor_spend = {}

    for inv in invoices_db:
        amt = inv.get("total_amount")
        if amt:
            amt = float(amt)
            total_spend += amt

            vendor = inv.get("vendor_name", "Unknown")
            vendor_spend[vendor] = vendor_spend.get(vendor, 0) + amt

    return {
        "total_invoices": total_invoices,
        "total_spend": total_spend,
        "spend_by_vendor": vendor_spend
    }


# 🌐 Serve frontend
@app.get("/ui", response_class=HTMLResponse)
def ui():
    with open("index.html", encoding="utf-8") as f:
        return f.read()