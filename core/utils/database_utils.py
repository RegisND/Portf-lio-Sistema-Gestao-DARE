import pyodbc
import pandas as pd # type: ignore
from config import ACCESS_DB

# CONSTANTES DE DESCRIÇÃO (Devem ser iguais aos nomes na coluna Descricao da AUX_STATUS)
STATUS_DESC_PENDENTE = "PENDENTE"
STATUS_DESC_APROVADO = "APROVADO"
STATUS_DESC_ERRO_DARE = "ERRO_DARE"   
STATUS_DESC_ENVIADO = "ENVIADO"
STATUS_DESC_CONCLUIDO = "CONCLUÍDO"    
     
CONN_STR = (
    r'DRIVER={Microsoft Access Driver (*.mdb, *.accdb)};'
    r'DBQ=' + ACCESS_DB + r';'
)

def conectar():
    return pyodbc.connect(CONN_STR)

def obter_id_status(descricao_status):
    """
    Busca o ID na tabela AUX_STATUS apenas para VALIDAR se o status existe.
    """
    conn = None
    try:
        conn = conectar()
        cursor = conn.cursor()
        
        sql = "SELECT ID FROM AUX_STATUS WHERE Descricao = ?"
        cursor.execute(sql, (descricao_status,))
        
        row = cursor.fetchone()
        if row:
            return row[0] # Retorna o ID se existir
        else:
            print(f" -> [AVISO CRÍTICO] Status '{descricao_status}' não cadastrado na AUX_STATUS!")
            return None
    except Exception as e:
        print(f" -> [ERRO] Falha ao validar status '{descricao_status}': {e}")
        return None
    finally:
        if conn: conn.close()  # noqa: E701

def verificar_ano_existe(ano_verificar):
    conn = None
    try:
        conn = conectar()
        cursor = conn.cursor()
        sql = "SELECT COUNT(*) FROM AUX_ANOS WHERE Ano = ?"
        cursor.execute(sql, (ano_verificar,))
        count = cursor.fetchone()[0]
        return count > 0
    except Exception as e:
        print(f"   -> [Aviso] Erro ao validar ano no banco: {e}")
        return False
    finally:
        if conn: conn.close()  # noqa: E701

def insert_dare_data(dare_data, processing_date):
    """
    Insere o TEXTO do status na tabela DAREs, mas valida antes se ele existe.
    """
    conn = None
    try:
        print(" -> Conectando ao banco de dados para inserção...")
        
        ano_extraido = dare_data.get('ano')
        descricao_status_alvo = STATUS_DESC_PENDENTE
        ano_gravacao = ano_extraido
        
        # Validação do Ano
        if not ano_extraido or not verificar_ano_existe(ano_extraido):
            print(f"   -> AVISO: Ano '{ano_extraido}' inválido.")
            print("   -> Salvando como ano '0' e status de Erro.")
            ano_gravacao = 0 
            descricao_status_alvo = STATUS_DESC_ERRO_DARE 

        # 1. VALIDA SE O STATUS EXISTE (Segurança)
        id_check = obter_id_status(descricao_status_alvo)
        
        if id_check is None:
            print(f"!! ERRO FATAL: O status '{descricao_status_alvo}' não existe na tabela auxiliar. Inserção abortada.")
            return False

        conn = conectar()
        cursor = conn.cursor()

        # 2. INSERÇÃO (Agora gravando o TEXTO 'descricao_status_alvo' em vez do ID)
        sql_insert = """
        INSERT INTO DAREs (
            Processo, Ano, NumeroDARE, DataPagamento, Valor, 
            DataAtendimento, Status, Matricula
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """

        valores = (
            dare_data.get('processo'),
            ano_gravacao,
            dare_data.get('dare'),
            dare_data.get('data_pagamento'),
            dare_data.get('valor'),
            processing_date,
            descricao_status_alvo,  # <--- VOLTOU A SER TEXTO ("PENDENTE")
            '99999'
        )

        cursor.execute(sql_insert, valores)
        conn.commit()
        print(f" -> Dados inseridos! (Status: {descricao_status_alvo})")
        return True 

    except pyodbc.Error as ex:
        print(f" -> ERRO ao inserir dados: {ex.args[0] if ex.args else ex}.")
        return False 
    finally:
        if conn: conn.close()  # noqa: E701

def ler_dados_pendentes():
    """
    Lê registros buscando pelo TEXTO 'PENDENTE'.
    """
    conn = None
    registros_pendentes = []

    # Valida só para garantir que não escrevemos errado no código
    if obter_id_status(STATUS_DESC_PENDENTE) is None: return []  # noqa: E701

    try:
        print(f" -> Buscando registros com Status = '{STATUS_DESC_PENDENTE}'...")
        conn = conectar()
        cursor = conn.cursor()

        # Busca pelo TEXTO
        sql_select = "SELECT Processo, Ano, NumeroDARE, DataPagamento, Valor FROM DAREs WHERE Status = ?"
        
        cursor.execute(sql_select, STATUS_DESC_PENDENTE)
        rows = cursor.fetchall()

        if rows:
            for row in rows:
                registros_pendentes.append({
                    "processo": row.Processo,
                    "ano": row.Ano,
                    "dare": row.NumeroDARE,
                    "data_pagamento": row.DataPagamento,
                    "valor": row.Valor
                })

        print(f" -> {len(registros_pendentes)} registro(s) pendente(s) encontrado(s).")
    except pyodbc.Error as ex:
        print(f" -> ERRO ao ler dados do banco: {ex}")
    finally:
        if conn: conn.close()  # noqa: E701

    return registros_pendentes

def atualizar_validacao_siam(processo, ano, novo_status_desc, matricula, data_atendimento):
    """
    Atualiza a coluna Status com o TEXTO, após validar se existe.
    """
    conn = None 
    try:
        # 1. Valida se o status existe na tabela auxiliar
        if obter_id_status(novo_status_desc) is None:
             print(f"[ERRO] Tentativa de gravar status inválido: {novo_status_desc}")
             return False

        conn = conectar()
        cursor = conn.cursor()

        # 2. Atualiza com o TEXTO
        sql = """
            UPDATE DAREs 
            SET 
                Status = ?, 
                Matricula = ?, 
                DataAtendimento = ?
            WHERE 
                Processo = ? AND Ano = ?
        """
        
        params = (
            novo_status_desc, # <--- Grava "ERRO_DATA", "APROVADO", etc.
            matricula if matricula else None,
            data_atendimento if data_atendimento else None,
            processo,
            ano
        )
        
        cursor.execute(sql, params)
        conn.commit()
        
        print(f"   -> DB Atualizado: Processo {processo}/{ano} -> Status '{novo_status_desc}'")
        return True 
    except Exception as ex:
        print(f"[ERRO] Falha ao atualizar validação: {ex}")
        return False
    finally:
        if conn: conn.close()  # noqa: E701

def buscar_dares_aprovadas():
    conn = None
    registros = []
    try:
        conn = conectar()
        cursor = conn.cursor()
        # Busca pelo TEXTO
        sql = "SELECT Processo, Ano FROM DAREs WHERE Status = ? ORDER BY Ano, Processo"
        cursor.execute(sql, STATUS_DESC_APROVADO)
        rows = cursor.fetchall()
        if rows:
            for row in rows:
                registros.append({"processo": row.Processo, "ano": row.Ano})
        return registros
    except Exception as ex:
        print(f" -> Erro ao buscar aprovados: {ex}")
        return []
    finally:
        if conn: conn.close()  # noqa: E701

def concluir_lote_dares(lista_processos):
    conn = None
    count = 0
    try:
        conn = conectar()
        cursor = conn.cursor()
        print(f" -> Atualizando {len(lista_processos)} registros para Status '{STATUS_DESC_ENVIADO}'...")
        
        sql = "UPDATE DAREs SET Status = ? WHERE Processo = ? AND Ano = ?"
        
        for item in lista_processos:
            cursor.execute(sql, (STATUS_DESC_ENVIADO, item['processo'], item['ano']))
            count += 1
            
        conn.commit()
        print(f" -> Sucesso! {count} registros atualizados.")
        return True
    except pyodbc.Error as ex:
        print(f" -> ERRO ao concluir lote no banco: {ex}")
        return False
    finally:
        if conn: conn.close()  # noqa: E701

def concluir_lista_especifica_processos(lista_processos):
    """
    Recebe uma lista de [{'processo': '...', 'ano': '...'}] e atualiza
    APENAS esses registros para 'CONCLUÍDO'
    """
    conn = None
    count = 0
    
    # Valida status
    if obter_id_status(STATUS_DESC_CONCLUIDO) is None:
        return False
    
    try:
        conn = conectar()
        cursor = conn.cursor()
        
        print(f" -> Iniciando atualização pontual de {len(lista_processos)} registros...")
        
        # SQL atualiza apenas se o processo bater e o status atual for 'ENVIADO'
        sql = """
            UPDATE DAREs
            SET Status = ?
            WHERE Processo = ? AND Ano = ? AND Status = ?
        """
        
        for item in lista_processos:
            # Parâmetros: NovoStatus, Processo, Ano, StatusAntigoObrigatorio
            params = (
                STATUS_DESC_CONCLUIDO,
                item['processo'],
                item['ano'],
                STATUS_DESC_ENVIADO
            )
            cursor.execute(sql, params)
            if cursor.rowcount > 0:
                count += 1
            else:
                print(f" -> [Aviso] Processo {item['processo']}/{item['ano']} não atualizado (talvez não esteja como ENVIADO).")
                
        conn.commit()
        print(f" -> SUCESSO! {count} de {len(lista_processos)} processos foram marcados como '{STATUS_DESC_CONCLUIDO}'.")
        return True
    
    except pyodbc.Error as ex:
        print(f" -> ERRO ao atualizar lista no banco: {ex}")
        return False
    finally:
        if conn: conn.close()  # noqa: E701
            
def obter_dataframe_completo():
    """
    Conecta no banco Access, busca TODOS os registros da tabela DAREs e retorna como um DataFrame do Pandas para exibição no Streamlit.
    """
    conn = None
    try:
        conn = conectar()
        
        # SQL para pegar todos os dados e ordenar pelos mais recentes
        sql = """
            SELECT
                ID, Processo, Ano, NumeroDARE, DataPagamento, Valor, DataAtendimento, Status, Matricula
            FROM DAREs
            ORDER BY Ano DESC, Processo DESC
        """
        
        # A mágica do Pandas: Lê o SQL e cria a tabela em uma linha!
        df = pd.read_sql(sql, conn)
        
        return df
    except Exception as e:
        print(f"[ERRO PANDAS] Falha ao buscar dados: {e}")
        # Em caso de erro, retorna um DataFrame vazio para não quebrar a tela
        return pd.DataFrame()
    finally:
        if conn: conn.close()  # noqa: E701

def atualizar_dado_generico(id_registro, campo, novo_valor):
    """
    Atualiza um campo específico de um registro baseado no ID.
    Usado para a edição inline na tela de pesquisa.
    """
    conn = None
    try:
        conn = conectar()
        cursor = conn.cursor()
        
        # Montamos a query de forma segura
        # Atenção: O nome da coluna (campo) não deve vir de input de usuário não confiável
        # Como vem do nosso código (nomes das colunas do DataFrame), é seguro.
        sql = f"UPDATE DAREs SET {campo} = ? WHERE ID = ?"
        
        cursor.execute(sql, (novo_valor, id_registro))
        conn.commit()
        return True
    except Exception as e:
        print(f"[ERRO DB] Falha ao atualizar ID {id_registro}: {e}")
        return False
    finally:
        if conn: conn.close()  # noqa: E701

def excluir_registro_por_id(id_registro):
    """
    Remove definitivamente um registro do banco pelo ID.
    """
    conn = None
    try:
        conn = conectar()
        cursor = conn.cursor()
        
        sql = "DELETE FROM DAREs WHERE ID = ?"
        cursor.execute(sql, (id_registro,))
        conn.commit()
        
        if cursor.rowcount > 0:
            return True
        else:
            print(f"[AVISO] ID {id_registro} não encontrado para exclusão.")
            return False
    except Exception as e:
        print(f"[ERRO DB] Falha ao excluir ID {id_registro}: {e}")
        return False
    finally:
        if conn: conn.close()  # noqa: E701
        
def buscar_detalhes_atendente(matricula):
    """
    Busca os dados completos de um atendente baseado na matrícula,
    realizando JOINs para obter os nomes da Unidade e do Período.
    """
    conn = None
    try:
        # Se a matrícula for nula, vazia, etc., não busca
        matricula_limpa = str(matricula).strip()
        if not matricula_limpa or matricula_limpa in ['', '99999', 'nan', 'None', '<NA>']:
            print(f"DEBUG: Matrícula '{matricula}' ignorada na busca.")
            return None

        conn = conectar()
        cursor = conn.cursor()
        
        # --- ESPIÃO Nº 2 ---
        print(f"DEBUG: Executando SQL para matrícula: '{matricula_limpa}'")
        
        # ======================================================================
        # SQL CORRIGIDO PARA O ACCESS (COM PARÊNTESES!)
        # ======================================================================
        sql = """
            SELECT 
                A.Nome, 
                A.Sobrenome, 
                U.NomeUnidade, 
                P.Periodo
            FROM (ATENDENTES A
            LEFT JOIN UNIDADES U ON A.ID_Unidade = U.ID_Unidade)
            LEFT JOIN PERIODOS P ON A.ID_Periodo = P.ID_Periodo
            WHERE TRIM(A.Matricula) = ?
        """
        # ======================================================================
        
        # Tente passar como string primeiro (é o mais comum para matrículas)
        cursor.execute(sql, (matricula_limpa,))
        row = cursor.fetchone()
        
        # Se sua matrícula no Access for NÚMERO, comente a linha de cima e descomente a de baixo:
        # cursor.execute(sql, (int(matricula_limpa),))
        
        # row = cursor.fetchone()
        
        # --- ESPIÃO Nº 3 ---
        print(f"DEBUG: Resultado do banco para '{matricula_limpa}': {row}")
        
        if row:
            # Monta o nome completo juntando Nome (índice 0) e Sobrenome (índice 1)
            nome_completo = f"{row[0]} {row[1]}".strip()
            
            return {
                'nome': nome_completo, # O frontend espera a chave 'nome'
                'unidade': row[2],     # O frontend espera a chave 'unidade'
                'turno': row[3]        # O frontend espera a chave 'turno' (Periodo)
            }
        else:
            return None # Matrícula não encontrada

    except Exception as e:
        print(f"[ERRO DB] Falha ao buscar atendente {matricula}: {e}")
        return None
    finally:
        if conn: conn.close()  # noqa: E701
