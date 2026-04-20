from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from ..database import get_connection
from ..dependencies import get_utilizador_atual

router = APIRouter(prefix="/problemas", tags=["Problemas"])

class ProblemaSchema(BaseModel):
    sala: str
    descricao: str
    prioridade: str

class EditarProblemaSchema(BaseModel):
    sala: str = None
    descricao: str = None
    prioridade: str = None

@router.post("/")
def criar_problema(dados: ProblemaSchema, utilizador = Depends(get_utilizador_atual)):
    if dados.prioridade not in ["baixo", "medio", "alto"]:
        raise HTTPException(status_code=400, detail="Prioridade inválida. Use: baixo, medio, alto")
    
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("""
            INSERT INTO problemas (autor_id, sala, descricao, prioridade)
            VALUES (%s, %s, %s, %s) RETURNING *
        """, (utilizador["id"], dados.sala, dados.descricao, dados.prioridade))
        conn.commit()
        return cur.fetchone()
    finally:
        cur.close()
        conn.close()

@router.get("/")
def listar_problemas(utilizador = Depends(get_utilizador_atual)):
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("""
            SELECT p.*, u.nome as autor_nome 
            FROM problemas p 
            JOIN utilizadores u ON p.autor_id = u.id
            WHERE p.estado = 'aberto'
            ORDER BY 
                CASE p.prioridade WHEN 'alto' THEN 1 WHEN 'medio' THEN 2 WHEN 'baixo' THEN 3 END,
                p.criado_em DESC
        """)
        return cur.fetchall()
    finally:
        cur.close()
        conn.close()

@router.get("/historico")
def ver_historico(utilizador = Depends(get_utilizador_atual)):
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("""
            SELECT p.*, u.nome as autor_nome 
            FROM problemas p 
            JOIN utilizadores u ON p.autor_id = u.id
            WHERE p.estado = 'resolvido'
            ORDER BY p.atualizado_em DESC
        """)
        return cur.fetchall()
    finally:
        cur.close()
        conn.close()

@router.patch("/{id}")
def editar_problema(id: int, dados: EditarProblemaSchema, utilizador = Depends(get_utilizador_atual)):
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT * FROM problemas WHERE id = %s", (id,))
        problema = cur.fetchone()
        
        if not problema:
            raise HTTPException(status_code=404, detail="Problema não encontrado")
        
        if problema["autor_id"] != utilizador["id"] and not utilizador["is_admin"]:
            raise HTTPException(status_code=403, detail="Sem permissão")
        
        campos = {}
        if dados.sala: campos["sala"] = dados.sala
        if dados.descricao: campos["descricao"] = dados.descricao
        if dados.prioridade: campos["prioridade"] = dados.prioridade
        
        if not campos:
            return problema
        
        set_clause = ", ".join([f"{k} = %s" for k in campos])
        valores = list(campos.values()) + [id]
        cur.execute(f"UPDATE problemas SET {set_clause}, atualizado_em = NOW() WHERE id = %s RETURNING *", valores)
        conn.commit()
        return cur.fetchone()
    finally:
        cur.close()
        conn.close()

@router.patch("/{id}/resolver")
def resolver_problema(id: int, utilizador = Depends(get_utilizador_atual)):
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT * FROM problemas WHERE id = %s", (id,))
        problema = cur.fetchone()
        
        if not problema:
            raise HTTPException(status_code=404, detail="Problema não encontrado")
        
        if problema["autor_id"] != utilizador["id"] and not utilizador["is_admin"]:
            raise HTTPException(status_code=403, detail="Sem permissão")
        
        cur.execute("UPDATE problemas SET estado = 'resolvido', atualizado_em = NOW() WHERE id = %s", (id,))
        conn.commit()
        return {"mensagem": "Problema marcado como resolvido"}
    finally:
        cur.close()
        conn.close()

@router.patch("/{id}/reabrir")
def reabrir_problema(id: int, utilizador = Depends(get_utilizador_atual)):
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT * FROM problemas WHERE id = %s", (id,))
        problema = cur.fetchone()
        
        if not problema:
            raise HTTPException(status_code=404, detail="Problema não encontrado")
        
        if problema["autor_id"] != utilizador["id"] and not utilizador["is_admin"]:
            raise HTTPException(status_code=403, detail="Sem permissão")
        
        cur.execute("UPDATE problemas SET estado = 'aberto', atualizado_em = NOW() WHERE id = %s", (id,))
        conn.commit()
        return {"mensagem": "Problema reaberto"}
    finally:
        cur.close()
        conn.close()

@router.delete("/{id}")
def apagar_problema(id: int, utilizador = Depends(get_utilizador_atual)):
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT * FROM problemas WHERE id = %s", (id,))
        problema = cur.fetchone()
        
        if not problema:
            raise HTTPException(status_code=404, detail="Problema não encontrado")
        
        if problema["autor_id"] != utilizador["id"] and not utilizador["is_admin"]:
            raise HTTPException(status_code=403, detail="Sem permissão")
        
        cur.execute("DELETE FROM problemas WHERE id = %s", (id,))
        conn.commit()
        return {"mensagem": "Problema apagado"}
    finally:
        cur.close()
        conn.close()

@router.delete("/historico")
def apagar_historico(utilizador = Depends(get_utilizador_atual)):
    if not utilizador["is_admin"]:
        raise HTTPException(status_code=403, detail="Sem permissão")
    
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("DELETE FROM problemas WHERE estado = 'resolvido'")
        conn.commit()
        return {"mensagem": "Histórico apagado"}
    finally:
        cur.close()
        conn.close()