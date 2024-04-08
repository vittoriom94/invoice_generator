import fastapi
from fastapi import UploadFile, Form
from starlette.templating import Jinja2Templates

import invoice_generator
import mail
from models import InvoicePostData

app = fastapi.FastAPI()
templates = Jinja2Templates(directory="../templates")


@app.get("/")
def index():
    # Return templates/index.html with FastApi
    return fastapi.responses.HTMLResponse(content=open("../templates/index.html").read())


@app.get("/new")
def new_index():
    # Return templates/index.html with FastApi
    return templates.TemplateResponse("new_items.html")


@app.post("/generate_invoice")
async def generate_invoice(data: str = Form(), files: list[UploadFile] = None):
    invoice = InvoicePostData.model_validate_json(data)
    invoice.convert_currency()
    pdf_bytes, filename = invoice_generator.generate_invoice(invoice.startDate, invoice.endDate, invoice.currentDate,
                                                             invoice.reimbursements)
    await mail.send_email(pdf_bytes, filename, files)

    return fastapi.responses.Response(pdf_bytes, headers={"Content-Disposition": f"attachment; filename={filename}"})
