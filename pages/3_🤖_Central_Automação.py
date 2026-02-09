import streamlit as st # type: ignore
import sys
import os
import time

# --- CONFIGURAÇÃO DA PÁGINA (Deve ser a primeira linha) ---
st.set_page_config(
    page_title="Central de Automação DARE",
    page_icon="🤖",
    layout="wide", # Usa a tela toda
    initial_sidebar_state="collapsed", # Esconde a barra lateral por padrão
)

# ==============================================================================
# 🔒 CHECAGEM DE SEGURANÇA (COPIAR PARA TODAS AS PÁGINAS)
# ==============================================================================
if 'authentication_status' not in st.session_state or st.session_state['authentication_status'] is not True:
    st.warning("⚠️ Você precisa fazer login para acessar esta página.")
    st.info("Redirecionando para a tela de login...")
    time.sleep(2) # Dá tempo de ler
    st.switch_page("app.py") # Chuta o usuário de volta para a página principal
    st.stop() # Para a execução do resto do código da página
# ==============================================================================

# --- BLOCO DE CONTROLE DE ACESSO (SÓ ADMIN) ---
if st.session_state.get('user_role') != 'admin':
    st.error("⛔ Acesso Negado. Esta página é restrita a administradores.")
    st.stop()
# ----------------------------------------------

# --- SETUP DE CAMINHOS ---
# Garante que o Python enxergue a pasta raiz e a pasta core
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.append(ROOT_DIR)

# --- IMPORTAÇÃO DOS ROBÔS (BACKEND) ---
try:
    from core import extractor
    from core import validator
    from core import consolidator
    from core import prodigi_task_bot
    from core import task_verifier
    
except ImportError as e:
    st.error(f"❌ Erro Crítico ao importar o Backend: {e}")
    st.info("Dica: Verifique se você arrumou os imports (import config, from core.utils...) dentro de todos os scripts na pasta 'core'.")
    st.stop()
    
# --- FUNÇÃO PARA CARREGAR CSS EXTERNO ---
def load_css(file_name):
    with open(file_name, encoding='utf-8') as f:
        st.markdown(f'<style>{f.read()}</style>', unsafe_allow_html=True)
        
# Carrega o arquivo de estilo
css_path = os.path.join(ROOT_DIR, 'assets', 'css', 'style.css')
load_css(css_path)

# --- FUNÇÃO PARA DESENHAR UM CARTÃO NEUMORPHIC ---
# Esta função cria o visual de um "card" e o botão associado
# --- FUNÇÃO PARA DESENHAR UM CARTÃO NEUMORPHIC ---
def desenhar_cartao(icone, titulo, descricao, nome_botao, funcao_backend, status_led="grey"):
    # Container com cor de fundo específica para o CSS aplicar o efeito 3D
    with st.container():
        # HTML para ícone, título e descrição com as classes do CSS
        # ATENÇÃO: Verifique se as f-strings (o 'f' antes das aspas) estão lá!
        st.markdown(f"""
            <div style="background-color: #262626; padding: 10px; border-radius: 15px;">
                <div class="big-icon">{icone}</div>
                <div class="card-title">{titulo}</div>
                <div class="card-desc">{descricao}</div>
                 <div style="margin-bottom: 15px;">
                    <span class="status-led-{status_led}"></span> 
                    <span style="color: #888; font-size: 12px; margin-left: 5px;">Status: Ocioso</span>
                </div>
            </div>
            """, unsafe_allow_html=True)
        
        # Botão do Streamlit
        # Usamos replace para garantir que a 'key' do botão seja única e sem espaços
        if st.button(nome_botao, key=titulo.replace(" ", "_") + "_btn"):
            if funcao_backend is None:
                st.warning("⚠️ Esta função ainda não foi conectada no app.py.")
            else:
                with st.spinner(f"🚀 Iniciando {titulo}... Por favor, aguarde e observe o terminal."):
                    try:
                        # --- CHAMA O SEU SCRIPT PYTHON AQUI ---
                        # É AQUI QUE ELE DEVERIA RODAR, SÓ QUANDO CLICA
                        funcao_backend.main() 
                        # --------------------------------------
                        st.success(f"✅ {titulo} finalizado com sucesso!")
                        time.sleep(3)
                        st.rerun()
                    except Exception as e:
                        st.error(f"❌ Erro durante a execução: {e}")
                        
# ==============================================================================
# LAYOUT DA PÁGINA PRINCIPAL (GRID)
# ==============================================================================

st.title("Automation Dashboard")
st.markdown("<h5 style='text-align: center; color: #888;'>Central de Controle de Robôs DARE</h5>", unsafe_allow_html=True)
st.markdown("---")
st.write("") # Espaçamento

# --- LINHA 1: TRÊS CARTÕES SUPERIORES ---
col1, col2, col3 = st.columns(3, gap="large")

with col1:
    # CARTÃO 1: Extração
    desenhar_cartao("☁️", "1. Extrair Dados", "Baixa e lê PDFs e dados do Site da Fazenda.", "Executar Extração", extractor)
    
with col2:
    # CARTÃO 2: Validação
    desenhar_cartao("🛡️", "2. Validação Prefeitura", "Confirma a baixa da DARE no sistema interno (SIAM).", "Executar Validação", validator)
    
with col3:
    # CARTÃO 3: Consolidação PDF
    # Exemplo de LED laranja (amber) para status de atenção
    desenhar_cartao("📄", "3. Gerar PDF Único", "Consolida todos os dados validados em um arquivo.", "Gerar PDF Consolidado", consolidator, status_led="amber")
    
st.write("") # Espaçamento vertical entre as linhas
st.write("")

# --- LINHA 2: DOIS CARTÕES INFERIORES CENTRALIZADOS ---
# Usamos colunas vazias (spacers) nas pontas para centralizar o meio
spacer_left, col4, col5, spacer_right = st.columns([1, 2, 2, 1], gap="large")

with col4:
    # CARTÃO 4: Disparar Tarefa
    desenhar_cartao("📨", "4. Criar Tarefa Prodigi", "Envia os arquivos consolidados para análise.", "Disparar Tarefa", prodigi_task_bot)
    
with col5:
    # CARTÃO 5: Verificar Status (JÁ CONECTADO!)
    # Passamos 'task_verifier' no penúltimo argumento e o LED verde
    desenhar_cartao("🤖", "5. Verificar Status", "Confirma finalização da tarefa pelo departamento.", "Verificar Agora", task_verifier, status_led="green")
    
st.markdown("---")
st.caption("@ 2026 Sistema DARE | Desenvolvido por Reginaldo | Versão Web 1.0")