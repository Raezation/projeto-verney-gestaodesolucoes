from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from .config import settings
from .routers import auth, admin, problemas, comentarios

limiter = Limiter(key_func=get_remote_address)

app = FastAPI(title="Suporte Técnico Escolar")
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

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