from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.routers import referencias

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

app.include_router(referencias.router)

app.mount("/referencias", StaticFiles(directory="referencias"), name="referencias")



@app.get("/health", tags=["Monitoramento"])
def health_check():
    return {"status": "ok", "message": "API operacional"}