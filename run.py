"""Local development entry point.

Runs the API with uvicorn. The port can be overridden with the PORT
environment variable (used by most cloud platforms).
"""

import os

import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8000")),
        reload=bool(os.getenv("RELOAD")),
    )
