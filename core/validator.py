import os
import time
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.by import By
import config

from core.utils.database_utils import (
    ler_dados_pendentes,
    atualizar_validacao_siam
)
from core.utils.siam_utils import (
    iniciar_navegador, login_siam, select_sistema, switch_to_new_window,
    navegar_tela_consulta_dare, consultar_processo, validar_dare_no_siam, resetar_consulta
)
from core.utils.file_utils import mover_arquivo_validado

def main():
    print("--- Iniciando Script de Validação de DAREs (Versão ID_Status) ---")
    
    os.makedirs(config.PROCESSED_FOLDER, exist_ok=True)
    os.makedirs(config.VALIDATION_ERROR, exist_ok=True)
    tarefas_pendentes = ler_dados_pendentes()
    
    if not tarefas_pendentes:
        print("\nNenhuma DARE pendente de validação. Encerrando o script.")
        return
    print(f"\nEncontrado(s) {len(tarefas_pendentes)} DARE(s) para validação.")
    
    driver = None
    try:
        driver = iniciar_navegador(config.EDGE_DRIVER_PATH, config.SIAM_URL)
        if not login_siam(driver, config.SIAM_USER, config.SIAM_PASS): raise Exception("Falha no login.")
        
        janelas_antigas = driver.window_handles
        if not select_sistema(driver, SISTEMA): raise Exception("Falha sistema.")
        if not switch_to_new_window(driver, janelas_antigas): raise Exception("Falha janela.")
        if not navegar_tela_consulta_dare(driver, config.PROX_TELA): raise Exception("Falha navegação.")

        for i, tarefa in enumerate(tarefas_pendentes):
            print(f"\n--------------------------------------------------")
            print(f"Processando item {i + 1}/{len(tarefas_pendentes)}: Processo={tarefa['processo']}-{tarefa['ano']}")
            
            resultado_consulta = consultar_processo(driver, tarefa['processo'], tarefa['ano'])
            status_bruto = resultado_consulta
            matricula = None
            data_atendimento = None
            
            if resultado_consulta == "CONSULTA_OK":
                status_bruto, matricula, data_atendimento = validar_dare_no_siam(driver, tarefa)
            
            print(f"  -> Resultado do Robô (Cru): {status_bruto}")
            
            # --- MAPA DE TRADUÇÃO (Para nomes exatos da tabela AUX_STATUS) ---
            status_banco_descricao = "ERRO_AMBOS" 
            
            if status_bruto == "APROVADO":
                status_banco_descricao = "APROVADO"
            elif "DATA" in status_bruto: 
                status_banco_descricao = "ERRO_DATA"
            elif "DARE" in status_bruto or "NUMERO" in status_bruto:
                status_banco_descricao = "ERRO_DARE"
            elif "NAO_ENCONTRADO" in status_bruto or "INEXISTENTE" in status_bruto:
                status_banco_descricao = "NÃO_BAIXADO"
            elif "VALOR" in status_bruto:
                status_banco_descricao = "ERRO_AMBOS" # Ajuste se criar ERRO_VALOR depois
            else:
                if resultado_consulta != "CONSULTA_OK":
                     status_banco_descricao = "NÃO_BAIXADO"
                else:
                     status_banco_descricao = "ERRO_AMBOS"
            
            print(f"  -> Traduzido para BD: {status_banco_descricao}")

            sucesso_db = atualizar_validacao_siam(
                tarefa['processo'], 
                tarefa['ano'], 
                status_banco_descricao, 
                matricula, 
                data_atendimento
            )

            if sucesso_db:
                mover_arquivo_validado(tarefa['processo'], tarefa['ano'], status_banco_descricao)
            
            if i + 1 < len(tarefas_pendentes): 
                if not resetar_consulta(driver, config.PROX_TELA): raise Exception("Falha ao resetar.")
                     
    except Exception as e:
        print(f"\n[FALHA GERAL] {e}")
    finally:
        if driver: driver.quit()

if __name__ == "__main__":
    from config import SISTEMA
    main()