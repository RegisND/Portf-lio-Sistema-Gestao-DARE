from selenium import webdriver
from selenium.webdriver.edge.options import Options
from selenium.webdriver.edge.service import Service
from webdriver_manager.microsoft import EdgeChromiumDriverManager
from selenium.webdriver.common.by import By
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
from config import EDGE_DRIVER_PATH, DEPARTAMENTO_DESTINO
import time

# --- Ação 1: Iniciar o Navegador (Automático) ---
def iniciar_navegador(site_url):
    """
    Inicia o navegador Edge usando o driver manual baixado.
    """
    print(f" -> Iniciando navegador (Modo Manual)...")
    print(f" -> Buscando driver em: {EDGE_DRIVER_PATH}")
    
    try:
        edge_options = Options()
        edge_options.add_argument("--allow-running-insecure-content")
        edge_options.add_argument("--ignore-certificate-errors")
        edge_options.add_argument('--ignore-ssl-errors')
        edge_options.add_experimental_option('excludeSwitches', ['enable-logging'])
        
        # Aponta diretamente para o arquivo que você baixou
        servico = Service(executable_path=EDGE_DRIVER_PATH)
        
        driver = webdriver.Edge(service=servico, options=edge_options)
        
        driver.get(site_url)
        driver.maximize_window()
        print(" -> Navegador iniciado com sucesso.")
        return driver
    
    except Exception as e:
        print("\n[ERRO FATAL] Não foi possível iniciar o driver do Edge.")
        print(f"Verifique se o arquivo existe em: {EDGE_DRIVER_PATH}")
        print(f"Erro original: {e}\n")
        raise

# --- Funções de Navegação e Login ---

def fazer_login(driver, usuario, senha):
    print(" -> Realizando login...")
    try:
        wait = WebDriverWait(driver, 10)
        
        campo_usuario = wait.until(EC.presence_of_element_located((By.ID, "j_username"))) 
        campo_usuario.send_keys(usuario)
        
        campo_senha = wait.until(EC.presence_of_element_located((By.ID, "j_password")))
        campo_senha.send_keys(senha)
        
        campo_senha.submit()
        print(" -> Login submetido com sucesso.")
        return True
    except Exception as e:
        print(f" -> ERRO no login: {e}")
        return False
    
def abrir_consulta_processo(driver):
    print(" -> Acessando a consulta de processos...")
    try:
        wait = WebDriverWait(driver, 10)
        
        wait.until(EC.frame_to_be_available_and_switch_to_it((By.ID, "idFrameMenu")))
        menu_item = wait.until(EC.element_to_be_clickable((By.ID, "itemMenu_64_1_5")))
        menu_item.click()
        
        driver.switch_to.default_content()
        return True
    except Exception as e:
        print(f" !! ERRO ao abrir consulta: {e}")
        driver.switch_to.default_content()
        return False
    
def preencher_dados_processo(driver, unidade, dare, ano):
    print(" -> Preenchendo dados do processo...")
    try:
        wait = WebDriverWait(driver, 10)
        
        wait.until(EC.frame_to_be_available_and_switch_to_it((By.ID, "idFrameMural")))
        
        campo_unidade = wait.until(EC.presence_of_element_located((By.ID, "procDocCorrespDTO.sgOrgaosetor")))
        campo_unidade.send_keys(unidade)
        
        driver.find_element(By.ID, "procDocCorrespDTO.nuProcessooficial").send_keys(dare)
        
        campo_ano = driver.find_element(By.ID, "procDocCorrespDTO.nuAno")
        campo_ano.send_keys(ano)
        campo_ano.send_keys(Keys.ENTER)
        print(" -> Busca enviada.")
        
        return True
    except Exception as e:
        print(f" !! ERRO ao preencher processo: {e}")
        driver.switch_to.default_content()
        return False

def anexar_arquivo(driver, caminho_arquivo):
    print(" -> Anexando arquivo...")
    try:
        wait = WebDriverWait(driver, 10)

        aba_anexos = wait.until(EC.element_to_be_clickable((By.ID, "aba_pecas")))
        aba_anexos.click()

        wait.until(EC.frame_to_be_available_and_switch_to_it((By.CSS_SELECTOR, "#iFrameDocumentos")))
        wait.until(EC.frame_to_be_available_and_switch_to_it((By.CSS_SELECTOR, "#frameNPasta")))
        
        botao_inserir = wait.until(EC.element_to_be_clickable((By.XPATH, "//*[@id='visoes-1']/ul/li[1]/a/span")))
        botao_inserir.click()
        
        campo_upload = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "[type='file']")))
        campo_upload.send_keys(caminho_arquivo)
        print("     -> Arquivo selecionado.")

        botao_enviar = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, ".mdl-button.botao-enviar")))
        botao_enviar.click()
        print("     -> Upload concluído.")

        return True
    except Exception as e:
        print(f" !! ERRO ao anexar: {e}")
        driver.switch_to.default_content()
        return False

def obter_info_paginas_ultimo_anexo(driver):
    print(" -> Lendo páginas do anexo...")
    try:
        wait = WebDriverWait(driver, 15)
        listas = wait.until(EC.presence_of_all_elements_located((By.CSS_SELECTOR, "ul.g-i")))
        
        if not listas: return None, None
        
        ultima_lista = listas[-1]
        elementos = ultima_lista.find_elements(By.CSS_SELECTOR, "span.i-nm")

        if not elementos: return None, None

        p1 = int(elementos[0].text.lower().replace("página", "").strip())
        p2 = int(elementos[-1].text.lower().replace("página", "").strip())
        
        print(f"     -> Páginas: {p1} a {p2}")
        return p1, p2
    except Exception as e:
        print(f" !! ERRO ao ler páginas: {e}")
        return None, None
    
# --- FUNÇÃO CRÍTICA: CRIAR TAREFA ---

def criar_tarefa(driver, texto_tarefa):
    """
    Cria a tarefa no Prodige preenchendo o formulário e enviando para o PGM-2.
    """
    print(" -> Criando nova tarefa...")
    try:
        wait = WebDriverWait(driver, 10)
        long_wait = WebDriverWait(driver, 20) 

        # 1. Navega até a aba de tarefas
        driver.switch_to.default_content()
        wait.until(EC.frame_to_be_available_and_switch_to_it((By.ID, "idFrameMural")))
        wait.until(EC.frame_to_be_available_and_switch_to_it((By.ID, "iFrameDocumentos")))
        wait.until(EC.frame_to_be_available_and_switch_to_it((By.ID, "mainFrame")))
        
        wait.until(EC.element_to_be_clickable((By.ID, "aba_tarefas"))).click()
        print("     -> Aba 'Tarefas' aberta.")

        # 2. Botão Criar Tarefa
        driver.switch_to.default_content()
        wait.until(EC.frame_to_be_available_and_switch_to_it((By.ID, "idFrameMural")))
        
        # Clica em "Outras Ações" (índice 1)
        wait.until(EC.presence_of_all_elements_located((By.CSS_SELECTOR, "#btValue")))[1].click()
        # Clica em "Criar Tarefa" (índice 0)
        wait.until(EC.presence_of_all_elements_located((By.CSS_SELECTOR, "#botaoCriarTarefa")))[0].click()
        
        # 3. Preenche Tipo
        driver.switch_to.default_content()
        wait.until(EC.frame_to_be_available_and_switch_to_it((By.ID, "idFrameMural")))
        wait.until(EC.frame_to_be_available_and_switch_to_it((By.CSS_SELECTOR, "#layerFormConsultaframe_tarefa")))
        
        input_tarefa = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, ".form-control.ng-pristine.ng-untouched.ng-valid")))
        input_tarefa.send_keys("Encaminhamento de Documento")
        
        wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, ".ng-binding.ng-scope.active"))).click()
        print("     -> Tipo selecionado.")

        # 4. Próximo
        long_wait.until(EC.element_to_be_clickable((By.XPATH, "//button[@ng-click='vm.proximo()']"))).click()
        
        # 5. Descrição
        campo_descricao = wait.until(EC.presence_of_element_located((By.ID, "descricao")))
        campo_descricao.click()
        campo_descricao.send_keys(texto_tarefa)
        print("     -> Descrição preenchida.")

        # --- NOVO: SELEÇÃO DO DEPARTAMENTO (pgm-2) ---
        
        # 6. Encontra o campo de busca de grupo/departamento
        campo_grupo = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "[ng-model='findParameters.sgGrupo']")))
        campo_grupo.clear()
        campo_grupo.send_keys(DEPARTAMENTO_DESTINO)
        time.sleep(1)
        campo_grupo.send_keys(Keys.TAB)
        print(F"     -> Pesquisando departamento '{DEPARTAMENTO_DESTINO}'...")
        
        # Tenta selecionar o resultado (geralmente um radio button na lista que aparece)
        # Esperamos um pouco para a lista carregar
        try:
            # Procura qualquer input radio que apareça após a busca
            radio_grupo = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "input[type='radio']")))
            radio_grupo.click()
            print("     -> Departamento selecionado na lista.")
        except TimeoutException:
            print("     -> Aviso: Não foi necessário clicar no radio button (ou não encontrado).")

        # --- FIM: CLICAR EM SALVAR/CRIAR ---
        
        # O botão tem ng-click="vm.salvar()". Esperamos ele ficar habilitado (sem 'disabled')
        print("     -> Aguardando botão 'Criar tarefa' habilitar...")
        botao_salvar = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "button[ng-click='vm.salvar()']")))
        
        # Clica!
        botao_salvar.click()
        print("     -> Botão 'Criar tarefa' clicado!")
        
        # Retorna
        driver.switch_to.default_content()
        return True

    except Exception as e:
        print(f" !! ERRO ao criar a tarefa: {e}")
        driver.switch_to.default_content()
        return False

def verificar_situacao_ultima_tarefa(driver):
    """
    Acessa a aba de tarefas e retorna um dicionário com o Status e a Data de Criação.
    Retorno: {'status': '...', 'data_criacao': 'DD/MM/YYYY ...'}
    """
    print(" -> Verificando situação da última tarefa...")
    try:
        wait = WebDriverWait(driver, 20)
        
        # --- 1. NAVEGAÇÃO ATÉ O FRAME TAREFAS ---
        driver.switch_to.default_content()
        wait.until(EC.frame_to_be_available_and_switch_to_it((By.ID, "idFrameMural")))
        
        try:
            link_aba = driver.find_element(By.XPATH, "//li[@id='aba_tarefas']//a")
        except:
            try:
                driver.switch_to.frame("mainFrame")
                link_aba = driver.find_element(By.XPATH, "//li[@id='aba_tarefas']//a")
            except:
                print(" !! Não achei a aba Tarefas.")
                return None

        driver.execute_script("arguments[0].click();", link_aba)
        time.sleep(3) 
        
        driver.switch_to.default_content()
        wait.until(EC.frame_to_be_available_and_switch_to_it((By.ID, "idFrameMural")))
        wait.until(EC.frame_to_be_available_and_switch_to_it((By.ID, "frameTarefas")))
        
        # --- 2. LER DADOS DA TABELA ---
        xpath_tabela = "//table[@st-table='vm.listaTarefas']"
        wait.until(EC.presence_of_element_located((By.XPATH, xpath_tabela)))
        
        # Coluna 6 = Situação (Status)
        xpath_status = "//table[@st-table='vm.listaTarefas']/tbody/tr[last()]/td[6]"
        
        # Coluna 2 = Data de criação (CORRIGIDO AQUI)
        xpath_data = "//table[@st-table='vm.listaTarefas']/tbody/tr[last()]/td[2]" 
        
        elm_status = wait.until(EC.visibility_of_element_located((By.XPATH, xpath_status)))
        elm_data = wait.until(EC.visibility_of_element_located((By.XPATH, xpath_data)))
        
        resultado = {
            "status": elm_status.text.strip(),
            "data_criacao": elm_data.text.strip()
        }
        
        print(f"    -> Dados encontrados: {resultado}")
        return resultado

    except Exception as e:
        print(f" !! ERRO ao ler tarefa: {e}")
        return None