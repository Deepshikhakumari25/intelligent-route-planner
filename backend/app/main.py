"""Application entry point:  py -m app.main  (from backend/)"""

import uvicorn

from .api.routes import app

if __name__ == "__main__":
    uvicorn.run("app.api.routes:app", host="0.0.0.0", port=8000, reload=False)
