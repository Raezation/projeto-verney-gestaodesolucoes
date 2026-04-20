from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, EmailStr
from passlib.context import CryptContext
from jose import JWTError, jwt
from datetime import datetime, timedelta
from ..database import get_connection
from ..config import settings
from ..dependencies import get_utilizador_atual
import secrets
import string
import smtplib
from email.mime.text import MIMEText
from fastapi import Request
from slowapi import Limiter
from slowapi.util import get_remote_address
from fastapi.security import OAuth2PasswordRequestForm


limiter = Limiter(key_func=get_remote_address)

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
@limiter.limit("5/minute")
def login(request: Request, dados: LoginSchema):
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

@router.post("/token")
@limiter.limit("5/minute")
def login_token(request: Request, form_data: OAuth2PasswordRequestForm = Depends()):
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT * FROM utilizadores WHERE username = %s", (form_data.username,))
        utilizador = cur.fetchone()

        if not utilizador:
            raise HTTPException(status_code=401, detail="Credenciais inválidas")

        if utilizador["estado"] == "pendente":
            raise HTTPException(status_code=403, detail="Conta ainda não aprovada")

        if utilizador["estado"] == "rejeitado":
            raise HTTPException(status_code=403, detail="Conta rejeitada")

        if not pwd_context.verify(form_data.password, utilizador["password_hash"]):
            raise HTTPException(status_code=401, detail="Credenciais inválidas")

        token = criar_token({"sub": utilizador["username"], "is_admin": utilizador["is_admin"]})

        return {"access_token": token, "token_type": "bearer"}
    finally:
        cur.close()
        conn.close()


@router.post("/mudar-password")
def mudar_password(dados: MudarPasswordSchema, utilizador = Depends(get_utilizador_atual)):
    conn = get_connection()
    cur = conn.cursor()
    try:
        if not pwd_context.verify(dados.password_atual, utilizador["password_hash"]):
            raise HTTPException(status_code=401, detail="Password atual incorreta")
        
        nova_hash = pwd_context.hash(dados.password_nova)
        cur.execute("""
            UPDATE utilizadores 
            SET password_hash = %s, forcar_mudanca_password = FALSE
            WHERE id = %s
        """, (nova_hash, utilizador["id"]))
        conn.commit()
        return {"mensagem": "Password alterada com sucesso"}
    finally:
        cur.close()
        conn.close()    

def enviar_email(destinatario: str, assunto: str, corpo: str):
    msg = MIMEText(corpo)
    msg['Subject'] = assunto
    msg['From'] = settings.mail_from
    msg['To'] = destinatario
    
    with smtplib.SMTP(settings.mail_server, settings.mail_port) as server:
        server.starttls()
        server.login(settings.mail_username, settings.mail_password)
        server.sendmail(settings.mail_from, destinatario, msg.as_string())

def gerar_password():
    caracteres = string.ascii_letters + string.digits
    return ''.join(secrets.choice(caracteres) for _ in range(10))

@router.post("/recuperar-password")
def recuperar_password(dados: RecuperarPasswordSchema):
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT * FROM utilizadores WHERE email = %s", (dados.email,))
        utilizador = cur.fetchone()
        
        if not utilizador:
            return {"mensagem": "Se o email existir receberás uma nova password."}
        
        nova_password = gerar_password()
        nova_hash = pwd_context.hash(nova_password)
        
        cur.execute("""
            UPDATE utilizadores 
            SET password_hash = %s, forcar_mudanca_password = TRUE
            WHERE id = %s
        """, (nova_hash, utilizador["id"]))
        conn.commit()
        
        enviar_email(
            destinatario=utilizador["email"],
            assunto="Nova password - Suporte Técnico Escolar",
            corpo=f"Olá {utilizador['nome']},\n\nA tua nova password é: {nova_password}\n\nAltera-a após o login."
        )
        
        return {"mensagem": "Se o email existir receberás uma nova password."}
    finally:
        cur.close()
        conn.close()

