import os
import shutil
import time
from datetime import date

# --- CORREÇÃO DOS IMPORTS ---
# Usamos imports absolutos a partir da raiz do projeto
# para funcionar quando chamado pelo Streamlit.

# Utils do Banco de Dados
from core.utils.database_utils import insert_dare_data

# Utils de OCR (Plano B)
from core.utils.dare_utils import (
    convert_pdf_to_images,
    extract_text_from_image,
    extract_process_data,
    extract_dare_number,
    extract_payment_value,
    extract_payment_date
)

# Utils de Data
from core.utils.date_utils import (
    get_previous_working_day
)

# Utils da Automação Web (Plano A)
from core.utils.portal_fazenda_utils import (
    iniciar_navegador_fazenda,
    acessar_portal_anonimo,
    navegar_para_consulta_dare, # Função de navegação inicial
    consultar_dados_dare,      # Função de consulta por DARE
    limpar_filtros_dare        # Função para resetar
)

# Configurações (na raiz)
import config
# Se preferir importar as constantes diretamente, use:
# from config import (INPUT_FOLDER, PENDING_VALIDATION, EXTRACTION_ERROR, POPPLER_PATH, EDGE_DRIVER_PATH, FAZENDA_URL)


# --- A MÁGICA: Envolver TODA a lógica na função main() ---
def main():
    # --- 1. CONFIGURAÇÃO INICIAL DAS PASTAS ---
    print("Verificando e criando pastas necessárias...")
    required_folders = [
        config.INPUT_FOLDER,
        config.PENDING_VALIDATION,
        config.EXTRACTION_ERROR
    ]
    for folder in required_folders:
        os.makedirs(folder, exist_ok=True)
    print("-> Pastas prontas para uso.")

    # --- 2. CÁLCULO DA DATA DE PROCESSAMENTO ---
    print("Calculando a data de processamento (dia útil anterior)...")
    today = date.today()
    processing_date = get_previous_working_day(today)
    print(f" -> Data a ser registrada: {processing_date.strftime('%d/%m/%Y')}")

    # --- 3. SETUP DO NAVEGADOR E NAVEGAÇÃO INICIAL (PLANO A) COM RETENTATIVAS ---
    driver = None
    login_sucesso = False
    navegacao_inicial_ok = False
    LOGIN_TENTATIVAS = 3

    for i in range(LOGIN_TENTATIVAS):
        print(f"\n--- Iniciando automação do Portal da Fazenda (Tentativa {i + 1}/{LOGIN_TENTATIVAS}) ---")
        try:
            # Tenta iniciar o navegador
            driver = iniciar_navegador_fazenda(config.EDGE_DRIVER_PATH)

            # Tenta o acesso anônimo
            if acessar_portal_anonimo(driver, config.FAZENDA_URL):
                login_sucesso = True

                # Tenta a navegação inicial para a tela de consulta
                print(" -> [WEB-Fazenda] Acesso OK. Navegando para a tela de consulta...")
                if navegar_para_consulta_dare(driver):
                    print(" -> [WEB-Fazenda] Navegação inicial para consulta OK.")
                    navegacao_inicial_ok = True
                    break # Sucesso total! Sai do loop.
                else:
                    print(f" -> [WEB-Fazenda] Falha ao navegar para consulta na Tentativa {i + 1}.")
                    driver.quit()
                    time.sleep(5) # Pausa antes de tentar TUDO de novo

            else:
                # Falha no acesso anônimo
                print(f" -> [WEB-Fazenda] Tentativa {i + 1} de acesso anônimo falhou (lógica interna).")
                driver.quit()
                time.sleep(5)

        except Exception as e:
            # Erros críticos (SSL, driver)
            print(f" -> [WEB-Fazenda] Erro inesperado na Tentativa {i + 1}: {e}")
            if driver:
                driver.quit()
            time.sleep(5)

    # Verifica se o setup completo (login + navegação) funcionou
    if not login_sucesso or not navegacao_inicial_ok:
        print("!! ERRO CRÍTICO: Falha no acesso ou navegação inicial. O Plano A (Web) será desabilitado.")
        if driver: driver.quit()
        driver = None # Garante que o Plano A não será usado

    # --- 4. PROCESSAMENTO PRINCIPAL DOS ARQUIVOS ---
    print("\n--- Iniciando processamento dos arquivos ---")
    try:
        arquivos_para_processar = [f for f in os.listdir(config.INPUT_FOLDER) if f.lower().endswith(".pdf")]
        total_arquivos = len(arquivos_para_processar)

        # --- NOVA VERIFICAÇÃO: Se não tiver arquivos, sai elegantemente ---
        if total_arquivos == 0:
            print("Nenhum arquivo PDF encontrado na pasta de entrada. Encerrando extração.")
            if driver:
                driver.quit()
            return # Sai da função main(), sem rodar o resto

        for index, file_name in enumerate(arquivos_para_processar):

            pdf_path = os.path.join(config.INPUT_FOLDER, file_name)
            print(f"\nProcessando arquivo {index + 1}/{total_arquivos}: {file_name}.")

            destination_path = os.path.join(config.EXTRACTION_ERROR, file_name)
            move_file = True

            try:
                # --- ETAPA A: Extração de Texto ---
                images = convert_pdf_to_images(pdf_path, config.POPPLER_PATH, grayscale=True)
                if not images:
                    print(" -> Erro: Não foi possível converter o arquivo para imagem.")
                    raise Exception("Falha na conversão do PDF.")

                print(" -> Extraindo o texto de cada página separadamente...")
                textos_por_pagina = [extract_text_from_image(img) for img in images]
                texto_completo = "\n".join(textos_por_pagina)

                # --- ETAPA B: Extrair Dados-Chave (Processo, Ano, DARE) ---
                dados_pdf = {}
                try:
                    dados_pdf['processo'], dados_pdf['ano'] = extract_process_data(texto_completo)
                except ValueError as e:
                    print(f"Aviso: {e} no arquivo {file_name}.")
                    dados_pdf['processo'], dados_pdf['ano'] = None, None

                try:
                    dados_pdf['dare'] = extract_dare_number(texto_completo)
                except ValueError as e:
                    print(f"Aviso: {e} no arquivo {file_name}.")
                    dados_pdf['dare'] = None

                # --- ETAPA C: LÓGICA DE EXTRAÇÃO (PLANO A / PLANO B) ---
                data_pagamento_final = None
                valor_pago_final = None

                # 1. Tenta o Plano A (Web)
                if dados_pdf.get('dare') and driver: # Verifica se temos DARE e se o driver está ativo
                    print(f" -> Iniciando Plano A: Consulta Web para DARE {dados_pdf['dare']}...")
                    data_pagamento_web, valor_pago_web = consultar_dados_dare(driver, dados_pdf['dare'])

                    if data_pagamento_web and valor_pago_web is not None: # Verifica se valor pode ser 0.0
                        print(" -> Plano A (Web) SUCESSO: Dados capturados.")
                        data_pagamento_final = data_pagamento_web
                        valor_pago_final = valor_pago_web
                    else:
                        print(" -> Plano A (Web) FALHOU. (Provavelmente o reCAPTCHA ou timeout).")
                else:
                    if not driver:
                        print(" -> Aviso: Plano A (Web) desabilitado pois o setup inicial falhou.")
                    else:
                        print(" -> Aviso: Número DARE não encontrado no PDF. Pulando Plano A.")

                # 2. Tenta o Plano B (OCR) se o Plano A falhar (ou para o valor)
                if data_pagamento_final is None: # Verifica se a data AINDA não foi pega
                    print(" -> Tentando Plano B (OCR) para Data de Pagamento...")
                    try:
                        data_pagamento_final = extract_payment_date(texto_completo, textos_por_pagina, dados_pdf['dare'])
                        print(f" -> Plano B (OCR) SUCESSO (Data): {data_pagamento_final}")
                    except (ValueError, TypeError) as e:
                        print(f" -> Plano B (OCR) FALHOU (Data): {e}")
                        data_pagamento_final = None # Garante que é None

                if valor_pago_final is None: # Verifica se o valor AINDA não foi pego
                    print(" -> Tentando Plano B (OCR) para Valor do Pagamento...")
                    try:
                        valor_pago_final = extract_payment_value(texto_completo)
                        print(f" -> Plano B (OCR) SUCESSO (Valor): {valor_pago_final}")
                    except ValueError as e:
                        print(f" -> Plano B (OCR) FALHOU (Valor): {e}")
                        valor_pago_final = None # Garante que é None

                # --- ETAPA D: Salvar e Mover ---
                dados_pdf['data_pagamento'] = data_pagamento_final
                dados_pdf['valor'] = valor_pago_final

                # Verifica se temos os dados mínimos para salvar e mover para validação
                if dados_pdf.get('processo') and dados_pdf.get('ano'):
                    sucesso_db = insert_dare_data(dados_pdf, processing_date)

                    if sucesso_db:
                        new_name = f"DARE_{dados_pdf['processo']}_{dados_pdf['ano']}.pdf"
                        destination_path = os.path.join(config.PENDING_VALIDATION, new_name)
                        print(f" -> Sucesso! Movendo o arquivo {new_name} para validação.")
                    else:
                        print("-> Erro ao salvar no DB. Movendo para pasta de erro.")
                else:
                    print(" -> Falha na extração (Processo/Ano). Movendo para a pasta de erro.")

            except Exception as e:
                print(f"!! ERRO INESPERADO ao processar {file_name}: {e}")
                destination_path = os.path.join(config.EXTRACTION_ERROR, file_name)

            finally:
                if move_file and os.path.exists(pdf_path):
                    try:
                        shutil.move(pdf_path, destination_path)
                    except Exception as move_e:
                        print(f"!! ERRO CRÍTICO ao tentar mover {file_name}: {move_e}")

            # --- Limpa os filtros no final de CADA iteração (exceto a última) ---
            if driver and (index + 1 < total_arquivos):
                print(" -> [WEB-Fazenda] Preparando para o próximo arquivo...")
                if not limpar_filtros_dare(driver):
                     print("!! ERRO CRÍTICO: Falha ao limpar filtros. Interrompendo.")
                     break # Sai do loop de arquivos

    # --- 5. FINALIZAÇÃO DO SCRIPT ---
    finally:
        # Garante que o navegador seja fechado, não importa o que aconteça
        if driver:
            print("\n--- Processamento concluído. Fechando navegador. ---")
            driver.quit()
        else:
            print("\n--- Processamento de todos os arquivos concluído ---")

# ==============================================================================
# PONTO DE ENTRADA (O Segredo)
# ==============================================================================
# Esta linha diz: "Só execute a função main() se eu rodar este arquivo DIRETAMENTE
# (ex: python extractor.py). Se eu for IMPORTADO por outro arquivo (como o app.py),
# NÃO FAÇA NADA até ser chamado."
if __name__ == "__main__":
    main()