import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv

from app.routers import referencias, analysis

load_dotenv()

app = FastAPI(
    title="KnowYourDrumming API",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], 
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

os.makedirs("referencias", exist_ok=True)

app.include_router(referencias.router)
app.include_router(analysis.router)

app.mount("/referencias", StaticFiles(directory="referencias"), name="referencias")

@app.get("/health", tags=["Monitoramento"])
def health_check():
    return {"status": "ok", "message": "API operacional"}