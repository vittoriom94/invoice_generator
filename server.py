import fastapi
from fastapi import UploadFile, Form

import invoice_generator
import mail
from models import InvoicePostData

app = fastapi.FastAPI()


@app.get("/")
def index():
    # Return templates/index.html with FastApi
    return fastapi.responses.HTMLResponse(content=open("templates/index.html").read())


@app.post("/generate_invoice")
async def generate_invoice(data: str = Form(), files: list[UploadFile] = None):
    invoice = InvoicePostData.model_validate_json(data)
    invoice.convert_currency()
    filename = invoice_generator.generate_invoice(invoice.startDate, invoice.endDate, invoice.currentDate,
                                                  invoice.reimbursements)
    mail.send_email(filename, [await file.read() for file in files])
    return fastapi.responses.FileResponse(filename, filename=filename.split("/")[-1])