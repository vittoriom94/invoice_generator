import datetime
import os
import sys
import time

import uvicorn

import server
import invoice_generator
import mail
from constants import INVOICE_FOLDER

if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "once":
        print("Running generating job.")
        invoice_generator.generate_invoice()
    elif len(sys.argv) == 2 and sys.argv[1] == "server":
        uvicorn.run(server.app, host="0.0.0.0", port=5000)
    else:
        while True:
            today = datetime.date.today()
            if today.day >= 15:
                files = sorted(os.listdir(INVOICE_FOLDER), reverse=True)
                if False and today.strftime("_%Y%m") in files[0]:
                    print(f"Invoice already exists: {files[0]}")
                else:
                    filename = invoice_generator.generate_invoice()
                    mail.send_email(filename)
                    # load_on_fiscozen(filename)
            time.sleep(3600)


