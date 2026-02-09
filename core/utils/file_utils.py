import os
import shutil
import re
from datetime import date
from datetime import datetime
from PyPDF2 import PdfMerger

from config import (
    PENDING_VALIDATION,
    PROCESSED_FOLDER,
    VALIDATION_ERROR,
    ARCHIVED_FOLDER,
    CONSOLIDATED_FOLDER,
    NETWORK_ROOT_FOLDER
)

# --- FUNÇÕES DE PROCESSAMENTO (MANTIDAS) ---

def mover_arquivo_validado(processo, ano, status):
    """Move arquivo da pasta Pendente para Processado ou Erro."""
    try:
        file_name = f"DARE_{processo}_{ano}.pdf"
        source_path = os.path.join(PENDING_VALIDATION, file_name)

        if not os.path.exists(source_path):
            print(f" -> Aviso: Arquivo {file_name} não encontrado na pasta de pendentes.")
            return

        destination_folder = PROCESSED_FOLDER if "APROVADO" in status else VALIDATION_ERROR
        destination_path = os.path.join(destination_folder, file_name)
        
        shutil.move(source_path, destination_path)
        print(f" -> Arquivo movido para: {destination_folder}")

    except Exception as e:
        print(f" !! ERRO ao tentar mover o arquivo {file_name}: {e}")

def get_sorted_pdf_list(folder_path):
    """Lista e ordena os PDFs para a consolidação."""
    file_data = []
    print(" -> Lendo e organizando a lista de arquivos para unificação...")
    
    for filename in os.listdir(folder_path):
        if filename.lower().endswith('.pdf') and 'dare_' in filename.lower():
            try:
                # O split aqui pode ser perigoso com o prefixo '01_'. 
                # Vamos ajustar levemente para ser mais robusto na leitura tbm.
                # Procura apenas os digitos dentro do nome
                numeros = re.findall(r'\d+', filename)
                if len(numeros) >= 2:
                    # Assume que os dois ultimos numeros sao Processo e Ano (caso tenha o 01 na frente)
                    # Ex: 01, 502832, 2005 -> pega 502832 e 2005
                    process_number = int(numeros[-2]) 
                    year = int(numeros[-1])
                    
                    full_path = os.path.join(folder_path, filename)
                    file_data.append((full_path, process_number, year))
            except (IndexError, ValueError):
                continue

    # Ordena por Ano depois Processo
    file_data.sort(key=lambda x: (x[2], x[1]))
    sorted_paths = [path for path, process, year in file_data]
    print(f" -> {len(sorted_paths)} arquivos ordenados com sucesso.")
    return sorted_paths

def merge_pdfs(pdf_list, output_path):
    """Cria o PDFzão consolidado."""
    merger = PdfMerger()
    for pdf in pdf_list:
        merger.append(pdf)
    merger.write(output_path)
    merger.close()
    print(f" -> PDFs unidos com sucesso em: {output_path}")

# --- FUNÇÕES NOVAS (PARA O TASK VERIFIER) ---

def listar_processos_na_pasta_archived():
    """
    Lê os arquivos na pasta ARCHIVED.
    IMPORTANTE: Usa re.search para ignorar o prefixo '01_' e guarda o nome_original.
    """
    lista_processos = []
    
    if not os.path.exists(ARCHIVED_FOLDER):
        print(f" -> [AVISO] Pasta de arquivamento não encontrada: {ARCHIVED_FOLDER}")
        return []
    
    arquivos = os.listdir(ARCHIVED_FOLDER)
    print(f" -> Analisando {len(arquivos)} arquivos na pasta de arquivados...")
    
    # Regex flexível: Procura DARE_Numero_Ano em qualquer parte do nome
    padrao = re.compile(r"DARE_(\d+)_(\d+)\.pdf", re.IGNORECASE)
    
    for arquivo in arquivos:
        match = padrao.search(arquivo) # .search é a chave aqui!
        if match:
            proc = match.group(1)
            ano = match.group(2)
            
            # Aqui está o segredo: Guardamos o nome EXATO (Ex: 01_DARE_...pdf)
            lista_processos.append({
                'processo': proc, 
                'ano': ano, 
                'nome_original': arquivo 
            })
            
    print(f" -> Identificamos {len(lista_processos)} processos válidos nos arquivos.")
    return lista_processos

def obter_caminho_dinamico(tipo="individual", data_string=None):
    """Gera o caminho da rede baseado na Data da Tarefa."""
    if data_string:
        try:
            data_obj = datetime.strptime(data_string[:10], "%d/%m/%Y")
        except ValueError:
            print(f"    -> [AVISO] Data '{data_string}' inválida. Usando data de HOJE.")
            data_obj = date.today()
    else:
        data_obj = date.today()

    ano = data_obj.strftime("%Y")
    dia_pasta = data_obj.strftime("%d-%m-%Y")
    
    meses = {
        1: "01 - Janeiro", 2: "02 - Fevereiro", 3: "03 - Março",
        4: "04 - Abril",   5: "05 - Maio",      6: "06 - Junho",
        7: "07 - Julho",   8: "08 - Agosto",    9: "09 - Setembro",
        10: "10 - Outubro", 11: "11 - Novembro", 12: "12 - Dezembro"
    }
    nome_mes = meses[data_obj.month]

    caminho_base_mes = os.path.join(NETWORK_ROOT_FOLDER, ano, nome_mes)

    if tipo == "individual":
        caminho_final = os.path.join(caminho_base_mes, "Arquivos", dia_pasta)
    else:
        caminho_final = os.path.join(caminho_base_mes, "Consolidados")

    if not os.path.exists(caminho_final):
        print(f" -> Criando estrutura de pastas na rede: {caminho_final}")
        os.makedirs(caminho_final, exist_ok=True)
    
    return caminho_final

def mover_arquivos_finais_para_rede(lista_processos, data_criacao_tarefa):
    """Move os arquivos usando o NOME ORIGINAL (com o prefixo 01_ se houver)."""
    print(f"\n--- INICIANDO MOVIMENTAÇÃO (Data Ref: {data_criacao_tarefa}) ---")
    sucesso_total = True
    
    # 1. Preparar Destinos
    try:
        destino_individuais = obter_caminho_dinamico("individual", data_criacao_tarefa)
        destino_consolidado = obter_caminho_dinamico("consolidado", data_criacao_tarefa)
    except Exception as e:
        print(f" [ERRO CRÍTICO] Falha na estrutura de pastas: {e}")
        return False

    # 2. Mover Consolidado
    try:
        dt_obj = datetime.strptime(data_criacao_tarefa[:10], "%d/%m/%Y")
        data_arq_str = dt_obj.strftime("%Y-%m-%d")
    except:
        data_arq_str = date.today().strftime("%Y-%m-%d")

    # Tenta achar o consolidado com a data da tarefa
    nome_consolidado = f"DAREs_Consolidadas_{data_arq_str}.pdf"
    origem_cons = os.path.join(CONSOLIDATED_FOLDER, nome_consolidado)
    dest_cons = os.path.join(destino_consolidado, nome_consolidado)
    
    # Fallback: Se não achar com data da tarefa, tenta com data de hoje
    if not os.path.exists(origem_cons):
        nome_hoje = f"DAREs_Consolidadas_{date.today().strftime('%Y-%m-%d')}.pdf"
        origem_cons = os.path.join(CONSOLIDATED_FOLDER, nome_hoje)

    if os.path.exists(origem_cons):
        try:
            shutil.move(origem_cons, dest_cons)
            print(f" -> Consolidado movido para: {dest_cons}")
        except Exception as e:
            print(f"    -> [ERRO] Falha ao mover consolidado: {e}")
            sucesso_total = False
    else:
        print(f" -> [AVISO] Consolidado não encontrado (verifique a data do arquivo).")
    
    # 3. Mover Individuais (AQUI ESTÁ A CORREÇÃO PRINCIPAL)
    print(f" -> Movendo {len(lista_processos)} arquivos individuais para: {destino_individuais}")
    
    for item in lista_processos:
        # Usa o nome exato encontrado no disco (01_DARE...pdf)
        nome_arquivo = item['nome_original'] 
        
        origem = os.path.join(ARCHIVED_FOLDER, nome_arquivo)
        destino = os.path.join(destino_individuais, nome_arquivo)
        
        if os.path.exists(origem):
            try:
                shutil.move(origem, destino)
                print(f"    -> OK: {nome_arquivo}")
            except Exception as e:
                print(f"    -> [ERRO] {nome_arquivo}: {e}")
                sucesso_total = False
        else:
            print(f"    -> [AVISO] Arquivo sumiu: {nome_arquivo}")
            
    return sucesso_total