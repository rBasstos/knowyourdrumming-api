from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import referencias

app = FastAPI(
    title="KnowYourDrumming API",
    version="1.0.0"
)

# Configuração do CORS (libera o acesso para o front-end)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], 
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Conecta os roteadores
app.include_router(referencias.router)


@app.get("/health", tags=["Monitoramento"])
def health_check():
    return {"status": "ok", "message": "API operacional"}