from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, EmailStr
from passlib.context import CryptContext
from jose import JWTError, jwt
from datetime import datetime, timedelta
from ..database import get_connection
from ..config import settings

router = APIRouter(prefix="/auth", tags=["Autenticação"])

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

class RegistoSchema(BaseModel):
    nome: str
    username: str
    email: EmailStr

class LoginSchema(BaseModel):
    username: str
    password: str

class MudarPasswordSchema(BaseModel):
    username: str
    password_atual: str
    password_nova: str

class RecuperarPasswordSchema(BaseModel):
    email: str

@router.post("/registar")
def registar(dados: RegistoSchema):
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT id FROM utilizadores WHERE username = %s OR email = %s", 
                    (dados.username, dados.email))
        if cur.fetchone():
            raise HTTPException(status_code=400, detail="Username ou email já existe")
        
        cur.execute("""
            INSERT INTO utilizadores (nome, username, email, password_hash, estado)
            VALUES (%s, %s, %s, %s, 'pendente')
        """, (dados.nome, dados.username, dados.email, ''))
        conn.commit()
        return {"mensagem": "Pedido de conta enviado. Aguarda aprovação do administrador."}
    finally:
        cur.close()
        conn.close()

def criar_token(data: dict):
    dados = data.copy()
    expira = datetime.utcnow() + timedelta(minutes=settings.access_token_expire_minutes)
    dados.update({"exp": expira})
    return jwt.encode(dados, settings.secret_key, algorithm=settings.algorithm)

@router.post("/login")
def login(dados: LoginSchema):
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT * FROM utilizadores WHERE username = %s", (dados.username,))
        utilizador = cur.fetchone()
        
        if not utilizador:
            raise HTTPException(status_code=401, detail="Credenciais inválidas")
        
        if utilizador["estado"] == "pendente":
            raise HTTPException(status_code=403, detail="Conta ainda não aprovada pelo administrador")
        
        if utilizador["estado"] == "rejeitado":
            raise HTTPException(status_code=403, detail="Conta rejeitada")
        
        if not pwd_context.verify(dados.password, utilizador["password_hash"]):
            raise HTTPException(status_code=401, detail="Credenciais inválidas")
        
        token = criar_token({"sub": utilizador["username"], "is_admin": utilizador["is_admin"]})
        
        return {
            "access_token": token,
            "token_type": "bearer",
            "forcar_mudanca_password": utilizador["forcar_mudanca_password"]
        }
    finally:
        cur.close()
        conn.close()