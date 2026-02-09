import streamlit as st # type: ignore
import sys
import os
import time
from datetime import date

st.set_page_config(
    page_title="Sistema DARE",
    page_icon="🏛️",
    layout="wide" # <--- O SEGREDO ESTÁ AQUI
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

# --- SETUP DE CAMINHOS ---
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if ROOT_DIR not in sys.path:
    sys.path.append(ROOT_DIR)

# --- IMPORTS DO BACKEND ---
try:
    # Importamos a função que o robô extrator já usa! Reutilização de código nota 10.
    from core.utils.database_utils import insert_dare_data
except ImportError as e:
    st.error(f"❌ Erro Crítico ao importar o Backend: {e}")
    st.stop()

# --- FUNÇÃO PARA CARREGAR CSS ---
def load_css(file_name):
    with open(file_name, encoding='utf-8') as f:
        st.markdown(f'<style>{f.read()}</style>', unsafe_allow_html=True)

css_path = os.path.join(ROOT_DIR, 'assets', 'css', 'style.css')
if os.path.exists(css_path):
    load_css(css_path)

# ==============================================================================
# LAYOUT DA PÁGINA DE CADASTRO
# ==============================================================================

st.title("📝 Novo Cadastro Manual")
st.markdown("---")
st.info("Utilize este formulário para inserir manualmente uma DARE no sistema.")

# --- FORMULÁRIO (st.form evita recarregamentos a cada digitação) ---
with st.form("form_cadastro_manual"):
    st.subheader("Dados da DARE")
    
    # Dividindo em duas colunas para ficar visualmente agradável
    col1, col2 = st.columns(2)
    
    with col1:
        input_processo = st.text_input("Número do Processo (*):", placeholder="Ex: 12345")
        input_ano = st.text_input("Ano do Processo (*):", placeholder="Ex: 2025", max_chars=4)
        input_dare = st.text_input("Número da DARE (*):", placeholder="Digite o número completo")
        
    with col2:
        # Data do Pagamento (Limite entre 2000 e Hoje)
        input_data_pagto = st.date_input(
            "Data do Pagamento (*):", 
            value=date.today(), 
            min_value=date(2000, 1, 1),
            max_value=date.today(),
            format="DD/MM/YYYY",
            key="dt_pagto" # Keys únicas ajudam a evitar conflitos
        )
        
        # --- NOVO CAMPO: Data do Atendimento ---
        input_data_atend = st.date_input(
            "Data do Atendimento (*):", 
            value=date.today(), 
            min_value=date(2000, 1, 1),
            max_value=date.today(), # Não pode atender no futuro!
            format="DD/MM/YYYY",
            key="dt_atend"
        )

        # Campo numérico para valor
        input_valor = st.number_input("Valor Pago (R$) (*):", min_value=0.0, format="%.2f", step=0.01)

    st.markdown("---")
    st.caption("(*) Campos obrigatórios.")

    # O botão de envio fica dentro do form
    submitted = st.form_submit_button("💾 Salvar Registro no Banco")

    # --- LÓGICA AO CLICAR NO BOTÃO SALVAR ---
    if submitted:
        # 1. Validação básica de campos vazios
        if not input_processo or not input_ano or not input_dare:
            st.error("⚠️ Por favor, preencha os campos obrigatórios: Processo, Ano e Número da DARE.")
        else:
            # 2. Prepara o dicionário de dados (igual ao que o robô extrator gera)
            # O Access aceita o objeto 'date' do Python diretamente na inserção
            dados_para_salvar = {
                'processo': input_processo,
                'ano': input_ano,
                'dare': input_dare,
                'data_pagamento': input_data_pagto, # Passamos o objeto date direto
                'valor': input_valor
            }
            
            # Data de atendimento é escolhida no formulário (para cadastro manual)
            data_atendimento_escolhida = input_data_atend
            
            # 3. Chama a função do backend para salvar
            with st.spinner("Conectando ao Access e salvando registro..."):
                # A função insert_dare_data já cuida de validar o ano e definir o status!
                sucesso = insert_dare_data(dados_para_salvar, data_atendimento_escolhida)
                
            # 4. Exibe o resultado
            if sucesso:
                st.success(f"✅ DARE {input_dare} cadastrada com sucesso!")
                st.info(f"Registro salvo com Data de Atendimento: {data_atendimento_escolhida.strftime('%d/%m/%Y')}")
                # Limpa o cache de dados para que a tela de pesquisa mostre o novo registro imediatamente se formos lá
                st.cache_data.clear()
            else:
                st.error("❌ Erro ao tentar salvar no banco de dados.")