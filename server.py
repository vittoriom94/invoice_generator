import fastapi

import invoice_generator
from models import InvoicePostData

app = fastapi.FastAPI()


@app.get("/")
def index():
    # Return templates/index.html with FastApi
    return fastapi.responses.HTMLResponse(content=open("templates/index.html").read())


@app.post("/generate_invoice/")
def generate_invoice(invoice: InvoicePostData):
    invoice.convert_currency()
    filename = invoice_generator.generate_invoice(invoice.startDate, invoice.endDate, invoice.currentDate,
                                                  invoice.reimbursements)

    return fastapi.responses.FileResponse(filename, filename=filename.split("/")[-1])
