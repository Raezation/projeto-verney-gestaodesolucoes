from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from .database import get_connection
from .config import settings

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

def get_utilizador_atual(token: str = Depends(oauth2_scheme)):
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
        username: str = payload.get("sub")
        if username is None:
            raise HTTPException(status_code=401, detail="Token inválido")
    except JWTError:
        raise HTTPException(status_code=401, detail="Token inválido")
    
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT * FROM utilizadores WHERE username = %s", (username,))
        utilizador = cur.fetchone()
        if not utilizador:
            raise HTTPException(status_code=401, detail="Utilizador não encontrado")
        return utilizador
    finally:
        cur.close()
        conn.close()

def get_admin_atual(utilizador = Depends(get_utilizador_atual)):
    if not utilizador["is_admin"]:
        raise HTTPException(status_code=403, detail="Acesso negado")
    return utilizador