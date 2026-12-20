import logging

import uvicorn

import config
import server

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    config.startup()  # migrate the database, import config.yml on the first start
    uvicorn.run(server.app, host="0.0.0.0", port=5000)
