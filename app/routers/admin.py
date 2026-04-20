from fastapi import APIRouter, HTTPException, Depends
from ..database import get_connection
from ..dependencies import get_admin_atual
import secrets
import string
from passlib.context import CryptContext

router = APIRouter(prefix="/admin", tags=["Admin"])

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def gerar_password():
    caracteres = string.ascii_letters + string.digits
    return ''.join(secrets.choice(caracteres) for _ in range(10))

@router.get("/pendentes")
def ver_pendentes(admin = Depends(get_admin_atual)):
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT id, nome, username, email, criado_em FROM utilizadores WHERE estado = 'pendente'")
        return cur.fetchall()
    finally:
        cur.close()
        conn.close()

@router.post("/aprovar/{id}")
def aprovar_utilizador(id: int, admin = Depends(get_admin_atual)):
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT * FROM utilizadores WHERE id = %s", (id,))
        utilizador = cur.fetchone()
        if not utilizador:
            raise HTTPException(status_code=404, detail="Utilizador não encontrado")
        
        password_temp = gerar_password()
        password_hash = pwd_context.hash(password_temp)
        
        cur.execute("""
            UPDATE utilizadores 
            SET estado = 'ativo', password_hash = %s, forcar_mudanca_password = TRUE
            WHERE id = %s
        """, (password_hash, id))
        conn.commit()
        
        return {
            "mensagem": f"Conta aprovada. Password temporária: {password_temp}",
            "password_temporaria": password_temp
        }
    finally:
        cur.close()
        conn.close()

@router.post("/rejeitar/{id}")
def rejeitar_utilizador(id: int, admin = Depends(get_admin_atual)):
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("UPDATE utilizadores SET estado = 'rejeitado' WHERE id = %s", (id,))
        conn.commit()
        return {"mensagem": "Conta rejeitada"}
    finally:
        cur.close()
        conn.close()

@router.delete("/utilizador/{id}")
def apagar_utilizador(id: int, admin = Depends(get_admin_atual)):
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("DELETE FROM utilizadores WHERE id = %s AND is_admin = FALSE", (id,))
        conn.commit()
        return {"mensagem": "Utilizador removido"}
    finally:
        cur.close()
        conn.close()

@router.get("/stats")
def ver_stats(admin = Depends(get_admin_atual)):
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT COUNT(*) as total FROM problemas")
        total = cur.fetchone()["count"]
        
        cur.execute("SELECT COUNT(*) as total FROM problemas WHERE estado = 'aberto'")
        abertos = cur.fetchone()["count"]
        
        cur.execute("SELECT COUNT(*) as total FROM problemas WHERE estado = 'resolvido'")
        resolvidos = cur.fetchone()["count"]
        
        cur.execute("SELECT COUNT(*) as total FROM problemas WHERE estado = 'aberto' AND prioridade = 'alto'")
        alto = cur.fetchone()["count"]
        
        cur.execute("SELECT COUNT(*) as total FROM problemas WHERE estado = 'aberto' AND prioridade = 'medio'")
        medio = cur.fetchone()["count"]
        
        cur.execute("SELECT COUNT(*) as total FROM problemas WHERE estado = 'aberto' AND prioridade = 'baixo'")
        baixo = cur.fetchone()["count"]
        
        cur.execute("SELECT COUNT(*) as total FROM utilizadores WHERE estado = 'ativo' AND is_admin = FALSE")
        professores = cur.fetchone()["count"]
        
        return {
            "total_problemas": total,
            "abertos": abertos,
            "resolvidos": resolvidos,
            "abertos_por_prioridade": {
                "alto": alto,
                "medio": medio,
                "baixo": baixo
            },
            "total_professores": professores
        }
    finally:
        cur.close()
        conn.close()