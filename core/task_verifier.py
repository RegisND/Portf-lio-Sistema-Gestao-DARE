import time
from config import (
    PRODIGI_URL, PRODIGI_USER, PRODIGI_PASS,
    PROCESSO_DESTINO_UNIDADE, 
    PROCESSO_DESTINO_DARE, 
    PROCESSO_DESTINO_ANO
)
# Imports novos
from core.utils.file_utils import listar_processos_na_pasta_archived, mover_arquivos_finais_para_rede
from core.utils.database_utils import concluir_lista_especifica_processos

from core.utils.prodige_utils import (
    iniciar_navegador, 
    fazer_login, 
    abrir_consulta_processo,
    preencher_dados_processo,
    verificar_situacao_ultima_tarefa
)

def main():
    print("--- INICIANDO VERIFICAÇÃO (BASEADA EM ARQUIVOS) ---")
    
    # 1. Ler quais processos estão nos arquivos físicos (archived_folder)
    # Esses são os únicos que nos interessam agora.
    lista_para_concluir = listar_processos_na_pasta_archived()
    
    if not lista_para_concluir:
        print(" -> Nenhum arquivo encontrado na pasta 'archived_folder'.")
        print(" -> Nada para verificar/atualizar. Encerrando.")
        return

    # 2. Login e Prodige
    driver = iniciar_navegador(PRODIGI_URL)
    if not fazer_login(driver, PRODIGI_USER, PRODIGI_PASS):
        print("Falha no login. Encerrando.")
        return

    try:
        # 3. Navegar até o Processo Mãe
        print(f" -> Buscando processo mãe: {PROCESSO_DESTINO_DARE}/{PROCESSO_DESTINO_ANO}")
        
        if not abrir_consulta_processo(driver):
            raise Exception("Falha ao abrir o menu de consulta.")
            
        if not preencher_dados_processo(driver, PROCESSO_DESTINO_UNIDADE, PROCESSO_DESTINO_DARE, PROCESSO_DESTINO_ANO):
            raise Exception("Falha ao pesquisar o processo destino.")
            
        time.sleep(3) 

        # 4. Verifica a tarefa
        dados_tarefa = verificar_situacao_ultima_tarefa(driver)
        
        if dados_tarefa:
            # Extrai as informações
            situacao = dados_tarefa['status']
            data_criacao = dados_tarefa['data_criacao']
            
            print(f" -> Status lido: '{situacao}'")
            print(f" -> Data da Tarefa: '{data_criacao}' (Usada para definir a pasta na rede)")
            
            st_upper = situacao.upper()
            
            if "FINALIZADA" in st_upper:
                print(" -> TAREFA FINALIZADA! Atualizando banco e movendo arquivos...")
                
                # 1. Atualiza Banco
                if concluir_lista_especifica_processos(lista_para_concluir):
                    print(" -> Banco atualizado com sucesso.")
                    
                    # 2. Move Arquivos (Passando a Data Correta!)
                    if mover_arquivos_finais_para_rede(lista_para_concluir, data_criacao):
                        print(" -> CICLO FINALIZADO! Arquivos movidos para a pasta correta na rede.")
                    else:
                        print(" -> Houve erros na movimentação de alguns arquivos.")
                else:
                    print(" -> Erro ao atualizar SQL. Arquivos mantidos no local por segurança.")
                    
            elif "EM ABERTO" in st_upper:
                print(" -> Tarefa ainda EM ABERTO. Nenhuma ação tomada.")
            else:
                print(f" -> Status '{situacao}' desconhecido.")
                
        else:
            print(" -> Não foi possível ler a tabela de tarefas.")
        
            

    except Exception as e:
        print(f"Erro: {e}")
    finally:
        print("\n--- Verificação Finalizada ---")
        # driver.quit()

if __name__ == "__main__":
    main()