# Em utils/portal_fazenda_utils.py
# FLUXO COMPLETO: Acesso Anônimo + PREENCHIMENTO RÁPIDO + Pausa para reCAPTCHA + Extração Bi-Modal + Limpeza

import time
import random # Mantido por segurança, mas não usado ativamente
from selenium import webdriver
from selenium.webdriver.edge.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from datetime import datetime 
from selenium.common.exceptions import TimeoutException, NoSuchElementException, StaleElementReferenceException 

# --- FUNÇÃO HELPER DE DIGITAÇÃO (REMOVIDA) ---
# A função _type_like_a_human foi removida.

# --- FUNÇÃO 1: INICIAR NAVEGADOR ---
def iniciar_navegador_fazenda(driver_path):
    """
    Configura e inicia o Edge Driver, ignorando erros SSL e logs.
    """
    service = Service(executable_path=driver_path)
    options = webdriver.EdgeOptions()
    
    # Opções para ignorar erros e limpar log
    options.add_argument('--ignore-certificate-errors')
    options.add_argument('--ignore-ssl-errors')
    options.add_experimental_option('excludeSwitches', ['enable-logging'])

    driver = webdriver.Edge(service=service, options=options)
    driver.implicitly_wait(5) 
    driver.maximize_window()
    print(" -> [WEB-Fazenda] Navegador iniciado e maximizado (ignorando erros SSL).")
    return driver

# --- FUNÇÃO 2: ACESSO ANÔNIMO (COM RETRY INTERNO) ---
def acessar_portal_anonimo(driver, url):
    """
    Acessa o portal público da Fazenda, lidando com o pop-up e retentando em caso de StaleElement.
    """
    tentativas = 3
    for i in range(tentativas):
        try:
            driver.get(url)
            print(" -> [WEB-Fazenda] Página inicial aberta.")
            
            ID_BOTAO_ANONIMO = "PageContent_btnAcessoAnonimo"
            WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.ID, ID_BOTAO_ANONIMO))
            ).click()
            
            print(" -> [WEB-Fazenda] Botão 'Acesso Anônimo' clicado. Aguardando pop-up...")
            
            ID_BOTAO_CONTINUAR_POPUP = "PageContent_ucConfirmar_btnConfOK"
            WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.ID, ID_BOTAO_CONTINUAR_POPUP))
            ).click()
            
            print(" -> [WEB-Fazenda] Pop-up 'Continuar' clicado. Acesso anônimo realizado.")
            return True 
            
        except StaleElementReferenceException:
            print(f" -> [WEB-Fazenda] Aviso: StaleElement detectado no acesso anônimo (Tentativa {i + 1}/{tentativas}). Retentando...")
            time.sleep(2) 
            continue 
        except Exception as e:
            print(f" -> [WEB-Fazenda] Falha GERAL ao tentar acesso anônimo: {e}")
            return False 
            
    print(f" -> [WEB-Fazenda] Falha no acesso anônimo após {tentativas} tentativas (StaleElement).")
    return False 

# --- FUNÇÃO 3: NAVEGAÇÃO INICIAL (COM RETRY INTERNO) ---
def navegar_para_consulta_dare(driver):
    """
    Executa os cliques iniciais para chegar à tela DARE, retentando em caso de StaleElement.
    """
    tentativas = 3
    for i in range(tentativas):
        try:
            print(" -> [WEB-Fazenda] Procurando menu 'Recolhimento Complementar'...")
            XPATH_BOTAO_RECOLHIMENTO = "//button[normalize-space(.//p) = 'Recolhimento Complementar']"
            WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.XPATH, XPATH_BOTAO_RECOLHIMENTO))
            ).click()
            print(" -> [WEB-Fazenda] Menu 'Recolhimento Complementar' clicado.")
            
            print(" -> [WEB-Fazenda] Aguardando pop-up de 'AVISO'...")
            XPATH_BOTAO_AVISO_OK = "//div[@class='modal-content']//button[normalize-space()='OK']"
            WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.XPATH, XPATH_BOTAO_AVISO_OK))
            ).click()
            print(" -> [WEB-Fazenda] Pop-up de 'AVISO' fechado.")
            
            CSS_SELECTOR_CAMPO_DARE = "[formcontrolname='numeroControleDare']"
            WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, CSS_SELECTOR_CAMPO_DARE))
            )
            print(" -> [WEB-Fazenda] Tela de consulta DARE carregada.")
            return True 
            
        except StaleElementReferenceException:
            print(f" -> [WEB-Fazenda] Aviso: StaleElement detectado na navegação inicial (Tentativa {i + 1}/{tentativas}). Retentando...")
            time.sleep(2)
            continue
        except Exception as e:
            print(f" -> [WEB-Fazenda] Falha GERAL durante a navegação inicial: {e}")
            return False
            
    print(f" -> [WEB-Fazenda] Falha na navegação inicial após {tentativas} tentativas (StaleElement).")
    return False

# --- FUNÇÃO 4: CONSULTA E EXTRAÇÃO (COM RETRY INTERNO e PREENCHIMENTO RÁPIDO) ---
def consultar_dados_dare(driver, numero_dare):
    """
    PREENCHE o DARE, clica, PAUSA, e espera por SUCESSO ou FALHA (erro DARE).
    Retenta 3x em caso de StaleElement.
    
    RETORNA: (objeto datetime.date, objeto float) ou (None, None)
    """
    tentativas = 3
    for i in range(tentativas):
        try:
            # --- ETAPA 1: PREENCHER E CONSULTAR ---
            CSS_SELECTOR_CAMPO_DARE = "[formcontrolname='numeroControleDare']"
            campo_dare = WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, CSS_SELECTOR_CAMPO_DARE))
            )
            time.sleep(0.5) 
            campo_dare.clear() 
            print(f" -> [WEB-Fazenda] Preenchendo DARE ({numero_dare})...")
            campo_dare.send_keys(numero_dare) 
            print(f" -> [WEB-Fazenda] Número do DARE inserido.")
            
            XPATH_BOTAO_CONSULTAR = "//button[@type='submit' and contains(., 'Consultar')]"
            WebDriverWait(driver, 10).until(
                 EC.element_to_be_clickable((By.XPATH, XPATH_BOTAO_CONSULTAR))
            ).click()
            print(f" -> [WEB-Fazenda] Botão 'Consultar' clicado.")
            
            # --- ETAPA 2: PAUSA PARA RECAPTCHA ---
            print("\n" + "="*50)
            print(" -> [AÇÃO HUMANA NECESSÁRIA]")
            print(" -> O modal reCAPTCHA deve estar visível.")
            print(" -> POR FAVOR, RESOLVA O 'Não sou um robô' E CLIQUE NO 'OK' DO MODAL.")
            print(" -> O robô está esperando os resultados aparecerem... (Timeout: 5 min)")
            print("="*50 + "\n")
            
            # --- ETAPA 3: ESPERA INTELIGENTE (3 VIAS) ---
            XPATH_LISTA_LI = "//li[b[normalize-space()='Data de Pagamento:']]"
            XPATH_TABELA_TBODY = "//table[contains(@class, 'table-bordered')]/tbody/tr"
            XPATH_MSG_ERRO = "//span[normalize-space()='A consulta não retornou resultados para os filtros informados']"

            print(" -> [WEB-Fazenda] Aguardando resultados (Sucesso-Lista OU Sucesso-Tabela OU Falha-Span)...")
            
            WebDriverWait(driver, 300).until(
                EC.any_of(
                    EC.presence_of_element_located((By.XPATH, XPATH_LISTA_LI)),
                    EC.presence_of_element_located((By.XPATH, XPATH_TABELA_TBODY)),
                    EC.presence_of_element_located((By.XPATH, XPATH_MSG_ERRO))
                )
            )
            
            # --- ETAPA 4: VERIFICAR O QUE APARECEU ---
            try:
                driver.find_element(By.XPATH, XPATH_MSG_ERRO)
                print(" -> [WEB-Fazenda] Falha: Mensagem 'A consulta não retornou resultados' detectada.")
                return (None, None) # Retorna falha (DARE inválida)
            except NoSuchElementException:
                print(" -> [WEB-Fazenda] reCAPTCHA resolvido! Resultados de SUCESSO detectados.")
                pass # Continua para a extração

            # --- ETAPA 5: EXTRAÇÃO (BI-MODAL) ---
            data_pagamento_str = None
            valor_pago_raw = None
            try:
                # Tenta Tabela
                print(" -> [WEB-Fazenda] Tentando extrair por Layout Tabela (Novo)...")
                linha_tabela = driver.find_element(By.XPATH, XPATH_TABELA_TBODY)
                data_element = linha_tabela.find_element(By.XPATH, "./td[3]") 
                valor_element = linha_tabela.find_element(By.XPATH, "./td[4]")
                data_pagamento_str = data_element.text
                valor_pago_raw = valor_element.text
                print(" -> [WEB-Fazenda] Extração por Tabela OK.")
            except NoSuchElementException:
                # Tenta Lista
                print(" -> [WEB-Fazenda] Layout Tabela não encontrado. Tentando Layout Lista (Antigo)...")
                try:
                    data_full_text = driver.find_element(By.XPATH, XPATH_LISTA_LI).text
                    valor_full_text = driver.find_element(By.XPATH, "//li[b[normalize-space()='Valor do DARE-SP:']]").text
                    data_pagamento_str = data_full_text.split(":")[-1].strip()
                    valor_pago_raw = valor_full_text.split(":")[-1].strip()
                    print(" -> [WEB-Fazenda] Extração por Lista OK.")
                except Exception as e_lista:
                    print(f" -> [WEB-Fazenda] Falha em AMBOS os layouts: {e_lista}")
                    raise ValueError("Não foi possível encontrar os dados em nenhum layout conhecido.")
            except Exception as e_tabela: 
                 print(f" -> [WEB-Fazenda] Erro ao extrair da tabela: {e_tabela}")
                 raise ValueError("Erro ao processar o layout da tabela.")

            # --- Limpeza e Formatação ---
            if not data_pagamento_str or not valor_pago_raw:
                 raise ValueError("Dados de data ou valor vieram vazios.")
                 
            data_pagamento_obj = datetime.strptime(data_pagamento_str, "%d/%m/%Y").date()
            valor_pago_str_limpo = valor_pago_raw.replace("R$", "").strip().replace(",", ".")
            valor_pago_obj = float(valor_pago_str_limpo)

            if data_pagamento_obj and valor_pago_obj is not None:
                print(f" -> [WEB-Fazenda] Dados encontrados: Data={data_pagamento_obj}, Valor={valor_pago_obj}")
                return (data_pagamento_obj, valor_pago_obj) # Sucesso! Retorna os dados
            else:
                raise ValueError("Resultados encontrados, mas dados não puderam ser formatados.")

        except StaleElementReferenceException:
            print(f" -> [WEB-Fazenda] Aviso: StaleElement detectado na consulta/extração (Tentativa {i + 1}/{tentativas}). Retentando...")
            time.sleep(2)
            continue # Tenta o loop 'for' novamente
            
        except Exception as e:
            print(f" -> [WEB-Fazenda] Falha GERAL ao consultar DARE: {e}")
            return (None, None) # Falha não recuperável

    # Se chegou aqui, falhou todas as 3 tentativas
    print(f" -> [WEB-Fazenda] Falha na consulta do DARE {numero_dare} após {tentativas} tentativas (StaleElement).")
    return (None, None)


# --- FUNÇÃO 5: LIMPAR FILTROS (COM RETRY INTERNO) ---
def limpar_filtros_dare(driver):
    """
    Clica no botão "Limpar Filtros", retentando em caso de StaleElement.
    """
    tentativas = 3
    for i in range(tentativas):
        try:
            print(" -> [WEB-Fazenda] Procurando botão 'Limpar Filtros'...")
            XPATH_BOTAO_LIMPAR = "//button[normalize-space()='Limpar Filtros']"
            time.sleep(1) 
            
            limpar_button = WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.XPATH, XPATH_BOTAO_LIMPAR))
            )
            limpar_button.click()
            time.sleep(1) 
            print(" -> [WEB-Fazenda] Filtros limpos.")
            return True # Sucesso!
            
        except StaleElementReferenceException:
             print(f" -> [WEB-Fazenda] Aviso: StaleElement detectado ao limpar filtros (Tentativa {i + 1}/{tentativas}). Retentando...")
             time.sleep(2)
             continue
        except (TimeoutException, NoSuchElementException):
            print(" -> [WEB-Fazenda] Aviso: Botão 'Limpar Filtros' não encontrado ou não clicável.")
            return True # Não é erro fatal
        except Exception as e:
            print(f" -> [WEB-Fazenda] Erro inesperado ao tentar limpar filtros: {e}")
            return False # Erro grave
            
    print(f" -> [WEB-Fazenda] Falha ao limpar filtros após {tentativas} tentativas (StaleElement).")
    return False