from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from ..database import get_connection
from ..dependencies import get_utilizador_atual

router = APIRouter(prefix="/problemas", tags=["Comentários"])

class ComentarioSchema(BaseModel):
    conteudo: str

@router.post("/{id}/comentarios")
def adicionar_comentario(id: int, dados: ComentarioSchema, utilizador = Depends(get_utilizador_atual)):
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT id FROM problemas WHERE id = %s", (id,))
        if not cur.fetchone():
            raise HTTPException(status_code=404, detail="Problema não encontrado")
        
        cur.execute("""
            INSERT INTO comentarios (problema_id, autor_id, conteudo)
            VALUES (%s, %s, %s) RETURNING *
        """, (id, utilizador["id"], dados.conteudo))
        conn.commit()
        return cur.fetchone()
    finally:
        cur.close()
        conn.close()

@router.get("/{id}/comentarios")
def ver_comentarios(id: int, utilizador = Depends(get_utilizador_atual)):
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("""
            SELECT c.*, u.nome as autor_nome
            FROM comentarios c
            JOIN utilizadores u ON c.autor_id = u.id
            WHERE c.problema_id = %s
            ORDER BY c.criado_em ASC
        """, (id,))
        return cur.fetchall()
    finally:
        cur.close()
        conn.close()

@router.delete("/{id}/comentarios/{comentario_id}")
def apagar_comentario(id: int, comentario_id: int, utilizador = Depends(get_utilizador_atual)):
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT * FROM comentarios WHERE id = %s AND problema_id = %s", (comentario_id, id))
        comentario = cur.fetchone()
        
        if not comentario:
            raise HTTPException(status_code=404, detail="Comentário não encontrado")
        
        if comentario["autor_id"] != utilizador["id"] and not utilizador["is_admin"]:
            raise HTTPException(status_code=403, detail="Sem permissão")
        
        cur.execute("DELETE FROM comentarios WHERE id = %s", (comentario_id,))
        conn.commit()
        return {"mensagem": "Comentário apagado"}
    finally:
        cur.close()
        conn.close()