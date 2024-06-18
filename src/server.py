import fastapi
from fastapi import UploadFile, Form
from starlette.staticfiles import StaticFiles
from starlette.templating import Jinja2Templates

import invoice_generator
import mail
from models import InvoicePostData, Plugin
from src.constants import CONFIG

app = fastapi.FastAPI()
app.mount("/static", StaticFiles(directory="../static"), name="static")
app.mount("/frontend", StaticFiles(directory="../invoice-generator-react/build"), name="frontend")
templates = Jinja2Templates(directory="../templates")

plugins = [Plugin(**entry) for entry in CONFIG["plugins"]]

@app.get("/")
def index():
    # Return templates/index.html with FastApi
    return fastapi.responses.HTMLResponse(content=open("../templates/index.html").read())


@app.get("/new")
def new_index(request: fastapi.Request):
    # Return templates/index.html with FastApi
    return templates.TemplateResponse("new_index.html", {"request": request})


@app.post("/generate_invoice")
async def generate_invoice(data: str = Form(), files: list[UploadFile] = None):
    if not files:
        files = []
    invoice = InvoicePostData.model_validate_json(data)
    invoice.convert_currency()
    pdf_bytes, filename = invoice_generator.generate_invoice(invoice.startDate, invoice.endDate, invoice.currentDate,
                                                             invoice.reimbursements)

    for plugin in plugins:
        if plugin.enabled:
            plugin.run(plugin.config, invoice, pdf_bytes, files)

    await mail.send_email(pdf_bytes, filename, files)

    return fastapi.responses.Response(pdf_bytes, headers={"Content-Disposition": f"attachment; filename={filename}"})
