import fastapi
from fastapi import UploadFile, Form
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError
from starlette.templating import Jinja2Templates

import einvoice_routes
import invoice_generator
from config import get_config
from models.requests import InvoicePostData

app = fastapi.FastAPI()
templates = Jinja2Templates(directory="../templates")

# Mount static files directory
app.mount("/static", StaticFiles(directory="../static"), name="static")
app.include_router(einvoice_routes.router)


# Global exception handler for Pydantic validation errors
@app.exception_handler(ValidationError)
async def validation_exception_handler(request, exc: ValidationError):
    return fastapi.responses.JSONResponse(
        status_code=422, content={"detail": exc.errors()}
    )


@app.get("/")
def index():
    # Return templates/index.html with FastApi
    return fastapi.responses.HTMLResponse(
        content=open("../templates/index.html").read()
    )


@app.post("/generate_invoice")
async def generate_invoice(data: str = Form(), files: list[UploadFile] = None):
    if not files:
        files = []
    invoice = InvoicePostData.model_validate_json(data)
    invoice.convert_currency()
    pdf_bytes, invoice_filename = invoice_generator.generate_invoice(
        invoice.startDate, invoice.endDate, invoice.currentDate, invoice.reimbursements
    )

    plugins = sorted(get_config().plugins, key=lambda x: x.order)

    for plugin in plugins:
        if plugin.enabled:
            await plugin.run(plugin.config, invoice, pdf_bytes, invoice_filename, files)

    return fastapi.responses.Response(
        pdf_bytes,
        headers={"Content-Disposition": f"attachment; filename={invoice_filename}"},
    )
