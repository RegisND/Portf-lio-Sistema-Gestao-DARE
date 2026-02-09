import os
import time
from datetime import date

# Imports de Configuração
import config

# Imports dos Utils
from core.utils.database_utils import buscar_dares_aprovadas, concluir_lote_dares # <--- Ajustado (plural)
from core.utils.text_utils import gerar_texto_tarefa_lote
from core.utils.prodige_utils import (
    iniciar_navegador, fazer_login, abrir_consulta_processo,
    preencher_dados_processo, anexar_arquivo, 
    obter_info_paginas_ultimo_anexo, criar_tarefa
)

def main():
    print("=== Iniciando Robô de Criação de Tarefa (Lote) ===")
    
    # 1. Verificar se o PDF consolidado de HOJE existe
    data_hoje_str = date.today().strftime("%Y-%m-%d")
    nome_pdf = f"DAREs_Consolidadas_{data_hoje_str}.pdf"
    caminho_pdf = os.path.join(config.CONSOLIDATED_FOLDER, nome_pdf)
    
    if not os.path.exists(caminho_pdf):
        print("ERRO: O arquivo consolidado de hoje não foi encontrado!")
        print(f"Procurado em: {caminho_pdf}")
        print("DICA: Rode o 'consolidator.py' primeiro.")
        return

    # 2. Buscar dados no banco (para gerar o texto)
    lista_processos = buscar_dares_aprovadas()
    if not lista_processos:
        print("Nenhum processo APROVADO encontrado no banco.")
        return

    print(" -> Arquivo PDF encontrado.")
    print(f" -> {len(lista_processos)} processos aprovados para listar no texto.")
    
    # 3. Automação Prodige
    driver = None
    try:
        # Inicia navegador
        driver = iniciar_navegador(config.PRODIGI_URL)
        time.sleep(1)
        
        if not fazer_login(driver, config.PRODIGI_USER, config.PRODIGI_PASS):
            raise Exception("Falha no login.")
        
        # Navega até o processo "Mãe" (Destino)
        if not abrir_consulta_processo(driver):
            raise Exception("Falha ao abrir consulta.")
            
        # --- AJUSTE AQUI: Usando PROCESSO_DESTINO_DARE ---
        if not preencher_dados_processo(driver, config.PROCESSO_DESTINO_UNIDADE, config.PROCESSO_DESTINO_DARE, config.PROCESSO_DESTINO_ANO):
            raise Exception(f"Falha ao buscar o processo destino: {config.PROCESSO_DESTINO_UNIDADE} {config.PROCESSO_DESTINO_DARE}/{config.PROCESSO_DESTINO_ANO}")
            
        time.sleep(2)
        
        # Anexa o PDF Consolidado
        if not anexar_arquivo(driver, caminho_pdf):
            raise Exception("Falha ao anexar o PDF consolidado.")
            
        # Pega as páginas (Essencial para o texto)
        pag_ini, pag_fim = obter_info_paginas_ultimo_anexo(driver)
        if not pag_ini:
            raise Exception("Falha ao obter números de página do anexo.")
            
        # 4. Gera o Texto Final
        texto_final = gerar_texto_tarefa_lote(lista_processos, pag_ini, pag_fim)
        
        print("\n--- Texto Gerado ---")
        print(texto_final)
        print("--------------------\n")
        
        # 5. Cria a Tarefa
        if criar_tarefa(driver, texto_final):
            print(" -> TAREFA CRIADA COM SUCESSO NO PRODIGE!")
            
            # --- ATUALIZAÇÃO FINAL DO BANCO ---
            # Chama a função correta (plural)
            if concluir_lote_dares(lista_processos):
                print(" -> Ciclo finalizado com sucesso. Registros marcados como ENVIADO.")
            else:
                print(" -> Tarefa criada, mas houve erro ao atualizar o banco.")
            
        else:
            print(" -> Falha ao criar a tarefa final.")
        
    except Exception as e:
        print(f"[ERRO CRÍTICO] {e}")
    finally:
        if driver:
            print("Encerrando navegador em 5s...")
            time.sleep(5)
            driver.quit()

if __name__ == "__main__":
    main()
    
