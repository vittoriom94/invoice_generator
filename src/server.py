import fastapi
from fastapi import UploadFile, Form
from starlette.staticfiles import StaticFiles
from starlette.templating import Jinja2Templates

import invoice_generator
from src.config import get_config
from src.models.requests import InvoicePostData

app = fastapi.FastAPI()
# app.mount("/static", StaticFiles(directory="../static"), name="static")
# app.mount("/frontend", StaticFiles(directory="../invoice-generator-react/build"), name="frontend")
templates = Jinja2Templates(directory="../templates")


@app.get("/")
def index():
    # Return templates/index.html with FastApi
    return fastapi.responses.HTMLResponse(content=open("../templates/index.html").read())


# @app.get("/new")
# def new_index(request: fastapi.Request):
#     # Return templates/index.html with FastApi
#     return templates.TemplateResponse("new_index.html", {"request": request})


@app.post("/generate_invoice")
async def generate_invoice(data: str = Form(), files: list[UploadFile] = None):
    if not files:
        files = []
    invoice = InvoicePostData.model_validate_json(data)
    invoice.convert_currency()
    pdf_bytes, invoice_filename = invoice_generator.generate_invoice(invoice.startDate, invoice.endDate, invoice.currentDate,
                                                             invoice.reimbursements)

    plugins = sorted(get_config().plugins, key=lambda x: x.order)

    for plugin in plugins:
        if plugin.enabled:
            await plugin.run(plugin.config, invoice, pdf_bytes, invoice_filename, files)

    return fastapi.responses.Response(pdf_bytes, headers={"Content-Disposition": f"attachment; filename={invoice_filename}"})
