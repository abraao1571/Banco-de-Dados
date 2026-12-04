import mysql.connector
from mysql.connector import Error

def conectar():
    try:
        conexao = mysql.connector.connect(
            host="127.0.0.1",
            port=3306,
            user="root",
            password="S@ntos32",  # Coloque a senha do seu MySQL se houver
            database="galeteria2_db"
        )
        return conexao
    except Error as e:
        print(f"Erro ao conectar ao MySQL: {e}")
        return None

def executar_consulta(query, params=None):
    conexao = conectar()
    if not conexao:
        return []
    cursor = conexao.cursor(dictionary=True)
    cursor.execute(query, params or ())
    resultados = cursor.fetchall()
    cursor.close()
    conexao.close()
    return resultados

def executar_comando(query, params=None):
    conexao = conectar()
    if not conexao:
        return False
    cursor = conexao.cursor()
    try:
        cursor.execute(query, params or ())
        conexao.commit()
        return True
    except Error as e:
        conexao.rollback()
        raise e
    finally:
        cursor.close()
        conexao.close()

def executar_insert_retornando_id(query, params=None):
    conn = conectar()
    if not conn:
        return None
    try:
        cursor = conn.cursor()
        cursor.execute(query, params or ())
        conn.commit()
        return cursor.lastrowid
    finally:
        cursor.close()
        conn.close()