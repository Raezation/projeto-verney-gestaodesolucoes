from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .config import settings
from .routers import auth, admin, problemas, comentarios

app = FastAPI(title="Suporte Técnico Escolar")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(problemas.router)
app.include_router(comentarios.router)

@app.get("/")
def root():
    return {"mensagem": "API de Suporte Técnico a funcionar"}