# Arquivo: utils/siam_utils.py

import time
import re
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.edge.options import Options
from selenium.webdriver.edge.service import Service
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.keys import Keys
from selenium.common.exceptions import TimeoutException, NoAlertPresentException, StaleElementReferenceException

def iniciar_navegador(caminho_webdriver, site_url):
    """ Inicia o navegador Edge com o caminho do driver explícito e opções avançadas. """
    print(" -> Iniciando navegador (método manual com opções avançadas)...")
    edge_options = Options()
    edge_options.add_argument("--allow-running-insecure-content")
    edge_options.add_argument("--ignore-certificate-errors")
    edge_options.add_experimental_option("excludeSwitches", ["enable-features=msSmartScreenProtection"])
    service = Service(executable_path=caminho_webdriver)
    driver = webdriver.Edge(service=service, options=edge_options)
    driver.get(site_url)
    driver.maximize_window()
    print(" -> Navegador iniciado com sucesso.")
    return driver

def login_siam(driver, usuario, senha):
    """ Realiza o login no sistema. """
    print(" -> Realizando login no SIAM...")
    try:
        wait = WebDriverWait(driver, 10)
        campo_usuario = wait.until(EC.presence_of_element_located((By.ID, "USERNAME"))) # Substitua se o ID for diferente
        campo_usuario.send_keys(usuario)
        campo_senha = driver.find_element(By.ID, "PASSWORD") # Substitua se o ID for diferente
        campo_senha.send_keys(senha)
        campo_senha.submit()
        print(" -> Login realizado com sucesso.")
        return True
    except Exception as e:
        print(f" !! ERRO inesperado durante o login: {e}")
        return False

def select_sistema(driver, sistema_value):
    """ Seleciona o sistema no menu dropdown com um duplo-clique. """
    print(f" -> Selecionando o sistema...")
    try:
        wait = WebDriverWait(driver, 10)
        select_element = wait.until(EC.presence_of_element_located((By.ID, "usrSysList")))
        select = Select(select_element)
        select.select_by_value(sistema_value)
        opcao_selecionada = select.first_selected_option
        ActionChains(driver).double_click(opcao_selecionada).perform()
        print("    -> Duplo-clique realizado.")
        return True
    except Exception as e:
        print(f" !! ERRO ao tentar selecionar o sistema: {e}")
        return False

def switch_to_new_window(driver, old_handles, timeout=10):
    """ Espera por uma nova janela e muda o foco do driver para ela. """
    print(" -> Aguardando e trocando para a nova janela...")
    try:
        wait = WebDriverWait(driver, timeout)
        wait.until(EC.number_of_windows_to_be(len(old_handles) + 1))
        new_handles = driver.window_handles
        new_window_handle = [h for h in new_handles if h not in old_handles][0]
        driver.switch_to.window(new_window_handle)
        print("    -> Foco alterado para a nova janela com sucesso.")
        return True
    except TimeoutException:
        print(" !! ERRO: Nenhuma nova janela apareceu a tempo.")
        return False

def navegar_tela_consulta_dare(driver, codigo_tela):
    """
    Missão: Sair da página principal e entrar no iframe da tela de consulta.
    É chamada apenas uma vez no início.
    """
    print(f" -> Navegando para a tela de consulta com o código '{codigo_tela}'...")
    
    # Tenta executar a navegação completa até 3 vezes
    try:
        wait = WebDriverWait(driver, 30)
        
        # 1. Garante que o foco está na página principal antes de qualquer ação
        driver.switch_to.default_content()
        campo_prox_tela = wait.until(EC.element_to_be_clickable((By.ID, "PROX_TELA")))
        campo_prox_tela.clear()
        campo_prox_tela.send_keys(codigo_tela)
        
        botao_ir = wait.until(EC.element_to_be_clickable((By.ID, "button1")))
        botao_ir.click()
        
        # 2. ### NOVA ETAPA DE CONFIRMAÇÃO ###
        # Em vez de esperar pelo iframe, esperamos pelo TÍTULO da página mudar.
        # Isso prova que a ação foi bem-sucedida e a página está estável.
        print("    -> Aguardando confirmação da navegação (título da página)...")
        wait.until(EC.text_to_be_present_in_element((By.ID, "lblPageInfo"), codigo_tela))
        print("    -> Navegação confirmada.")

        # 3. Espera o resultado da ação: o iframe da tela de consulta
        print("    -> Aguardando e entrando no iframe da tela de consulta...")
        wait.until(EC.frame_to_be_available_and_switch_to_it((By.ID, "iframe1")))
        
        # 4. Confirma que o conteúdo do iframe carregou
        wait.until(EC.presence_of_element_located((By.ID, "PROC_NUMJ")))
        
        print("    -> Sucesso! Estamos dentro do iframe de consulta.")
        return True
        
    except Exception as e:
        print(f" !! ERRO CRÍTICO ao tentar navegar para a tela de consulta: {e}")
        # Tenta tirar um print da tela para nos ajudar a depurar o erro
        try:
            driver.save_screenshot('screenshot_erro_navegacao.png')
            print("    -> Screenshot do erro salvo como 'screenshot_erro_navegacao.png'")
        except:
            print("    -> Falha ao tirar screenshot do erro.")
        return False

def consultar_processo(driver, processo, ano, timeout=20):
    """
    Preenche os campos, envia a busca e retorna o status da consulta.
    Versão robusta que garante o foco no iframe e a conversão de dados para string.
    """
    print(f" -> Consultando processo {processo}/{ano}...")
    try:
        wait = WebDriverWait(driver, timeout)

        proc_input = wait.until(EC.presence_of_element_located((By.ID, "PROC_NUMJ")))
        proc_input.clear()
        proc_input.send_keys(str(processo))

        ano_input = wait.until(EC.presence_of_element_located((By.ID, "ANO2")))
        ano_input.clear()
        ano_input.send_keys(str(ano))

        ano_input.send_keys(Keys.ENTER)

        # Lógica para verificar o resultado (alerta ou sucesso)
        short_wait = WebDriverWait(driver, 5)
        try:
            alert = short_wait.until(EC.alert_is_present())
            alert_text = alert.text
            print(f"    -> Alerta detectado: {alert_text}")
            alert.accept()
            return "PROCESSO_NAO_BAIXADO"
        except TimeoutException:
            wait.until(
                lambda d: d.find_element(By.ID, "OBS1_60").get_attribute('value').strip() in ["Fim de Pesquisa", "CONTINUAR PESQUISA"]
            )
            print("    -> Consulta do processo realizada com sucesso (página de resultados carregada).")
            return "CONSULTA_OK"
    except Exception as e:
        print(f" !! ERRO na função consultar_processo: {e}")
        return "ERRO_CONSULTA"
    
def _parse_info_atendente(texto_completo):
    """
    Recebe uma string como 'Matr.XXXXX 08/09/2025 07:18' e extrai apenas o número da matrícula.
    """
    if not texto_completo:
        return None
    
    # Procura por um ou mais dígitos (\d+) que vêm depois da "Matr."
    match = re.search(r"Matr\.(\d+)", texto_completo, re.IGNORECASE)
    if match:
        return match.group(1) # Retorna apenas o grupo de dígitos
    
    return None # Retorna None se não encontrar o padrão

def extrair_dare_info(driver, timeout=10):
    """
    Na tela de resultados, extrai as informações da DARE, a data e a matrícula do atendente.
    """
    print(" -> Extraindo informações da DARE da tela de resultados...")
    try:
        wait = WebDriverWait(driver, timeout)

        campo_dare = wait.until(EC.presence_of_element_located((By.ID, "TXT_NUM_DARE")))
        dare_siam = campo_dare.get_attribute('value')

        campo_data = wait.until(EC.presence_of_element_located((By.ID, "DTPG_DARE")))
        data_siam_raw = campo_data.get_attribute('value')

        # Converte a data do formato DDMMAAAA para DD/MM/AAAA
        data_siam = f"{data_siam_raw[0:2]}/{data_siam_raw[2:4]}/{data_siam_raw[4:8]}" if len(data_siam_raw) == 8 else data_siam_raw

        campo_atendente = wait.until(EC.presence_of_element_located((By.ID, "ALFA4_28")))
        info_atendente_completa = campo_atendente.get_attribute('value')

        # ### ADICIONE ESTA LINHA DE DEBUGGING AQUI ###
        print(f"    -> [DEBUG] Texto do atendente para análise: '{info_atendente_completa}'")

        # Usa a nossa nova função para limpar a string e pegar só a matrícula
        matricula_atendente = _parse_info_atendente(info_atendente_completa)

        print(f"    -> Informações extraídas: DARE={dare_siam}, Data={data_siam}, Matrícula='{matricula_atendente}'")

        return dare_siam, data_siam, matricula_atendente
    except Exception as e:
        print(f" !! ERRO ao tentar extrair as informações da tela: {e}")
        return None, None, None

def validar_dare_no_siam(driver, tarefa):
    """
    Valida a DARE no SIAM e agora também extrai a matrícula e a data real do atendimento.

    Retorna: (status_final, matricula, data_atendimento)
    """
    matricula = None
    data_atendimento = None

    try:
        # --- ETAPA DE EXTRAÇÃO DA DATA E MATRÍCULA ---
        # ID do respectivo campo com as informações buscadas.
        ID_CAMPO_ATENDIMENTO = "ALFA4_28"

        # Pega o texto completo do campo (Ex.: "Matr.48887 31/10/2025 15:51")
        texto_completo = driver.find_element(By.ID, ID_CAMPO_ATENDIMENTO).get_attribute("value")

        # Define os padrões de Regex
        padrao_matricula = r"Matr\.?(\d+)" # Procura "Matr." ou "Matr" seguido de números
        padrao_data = r"(\d{2}/\d{2}/\d{4})" # Procura uma data no formato DD/MM/AAAA

        # Busca a Matrícula
        match_matricula = re.search(padrao_matricula, texto_completo)
        if match_matricula:
            matricula = match_matricula.group(1) # Pega "48887"
            print(f" -> Matrícula encontrada: {matricula}")

        # Busca a Data
        match_data = re.search(padrao_data, texto_completo)
        if match_data:
            data_str = match_data.group(1) # Pega "31/10/2025"
            # Converte a string da data para um objeto 'date' do Python
            data_atendimento = datetime.strptime(data_str, "%d/%m/%Y").date()
            print(f" -> Data de atendimento encontrada: {data_atendimento}")

    except Exception as e:
        print(f" -> Aviso: Falha ao extrair matrícula/data do campo 'ALFA4_28': {e}")
    
    # A variável 'info_atendente' aqui é a nossa matrícula
    dare_siam, data_siam_str, info_atendente_legado = extrair_dare_info(driver)
    
    # (Se a extração do ALFA4_28 falhar, podemos usar o 'info_atendente_legado' como fallback)
    if matricula is None:
        matricula = info_atendente_legado
        print(f" -> Usando matrícula legada como fallback: {matricula}")

    if dare_siam is None:
        # Erro na extração dos dados de comparação
        # --- 3. RETORNA 3 VALORES ---
        return "ERRO_EXTRACAO_SIAM", matricula, data_atendimento
    
    # --- 1. USA 'tarefa' ---
    print(f"    -> Banco de Dados: DARE={tarefa['dare']}, Data={tarefa['data_pagamento']}")
    print(f"    -> Site do SIAM:   DARE={dare_siam}, Data={data_siam_str}")
    print(f"    -> Info Atendente: {matricula}") # Imprime a matrícula final

    # --- LÓGICA DE COMPARAÇÃO INTELIGENTE ---
    dare_banco_str = str(tarefa['dare'] or '').strip()
    dare_siam_str = str(dare_siam or '').strip()

    # Normaliza as datas para o mesmo formato antes de comparar
    data_banco_obj = tarefa['data_pagamento'].date() if tarefa['data_pagamento'] else None
    
    data_siam_obj = None
    
    # A função extrair_dare_info já formata a data para DD/MM/AAAA. Ajustando a lógica.
    if data_siam_str and len(data_siam_str) == 10:
        try:
            data_siam_obj = datetime.strptime(data_siam_str, '%d/%m/%Y').date()
        except ValueError:
            data_siam_obj = None # Ignora se o formato for inválido
    
    dare_correta = (dare_banco_str == dare_siam_str)

    # --- 2. CORREÇÃO NA COMPARRAÇÃO DE DATAS ---
    data_correta = (data_banco_obj is not None and data_siam_obj is not None and data_banco_obj == data_siam_obj)

    # --- 3. RETORNA 3 VALORES EM TODOS OS CASOS ---
    if dare_correta and data_correta:
        return "APROVADO", matricula, data_atendimento
    elif not dare_correta and data_correta:
        return "ERRO_DARE_DIVERGENTE", matricula, data_atendimento
    elif dare_correta and not data_correta:
        return "ERRO_DATA_DIVERGENTE", matricula, data_atendimento
    else:
        return "ERRO_AMBOS_DIVERGENTES", matricula, data_atendimento
    
def resetar_consulta(driver, codigo_tela):
    """
    Reseta a tela para uma nova consulta de forma robusta. Assume que o driver JÁ ESTÁ
    dentro do iframe1, digita o código da tela no campo 'TELA' para forçar o
    recarregamento do formulário, e então entra novamente no iframe recarregado.
    """
    print(" -> Resetando formulário para a próxima consulta...")
    try:
        wait = WebDriverWait(driver, 20)
        
        # 1. Encontra o campo de navegação 'TELA' (já estamos dentro do iframe1)
        campo_tela = wait.until(EC.element_to_be_clickable((By.ID, "TELA")))

        # 2. Digita o código da tela de consulta para forçar o recarregamento
        campo_tela.send_keys(codigo_tela)
        campo_tela.send_keys(Keys.ENTER)

        # 3. CRUCIAL: Após a ação, o iframe antigo é destruído.
        #    Primeiro, voltamos o foco do driver para a página principal.
        driver.switch_to.default_content()

        # 4. Agora, esperamos o NOVO iframe1 aparecer e entramos nele.
        wait.until(EC.frame_to_be_available_and_switch_to_it((By.ID, "iframe1")))

        # 5. Confirmamos que a tela recarregou esperando por um elemento chave
        wait.until(EC.element_to_be_clickable((By.ID, "PROC_NUMJ")))

        print("    -> Formulário resetado com sucesso.")
        return True
    except Exception as e:
        print(f" !! ERRO ao tentar resetar o formulário de consulta: {e}.")
        # Se algo der errado, é crucial voltar ao conteúdo principal para não travar o loop
        return False