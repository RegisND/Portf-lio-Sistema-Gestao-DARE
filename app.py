import streamlit as st # type: ignore
import sys
import os
import time

# --- CONFIGURAÇÃO DA PÁGINA ---
st.set_page_config(
    page_title="Sistema DARE",
    page_icon="🏛️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- SETUP DE CAMINHOS ---
ROOT_DIR = os.path.abspath(os.path.dirname(__file__))
sys.path.append(ROOT_DIR)

# ==============================================================================
# USUÁRIOS
# ==============================================================================
USERS = {
    "reginaldo": {"name": "Reginaldo Admin", "password": "123", "role": "admin"},
    "atendente": {"name": "Operador Padrão", "password": "abc", "role": "operador"}
}

# ==============================================================================
# SESSÃO E LOGOUT
# ==============================================================================
if 'authentication_status' not in st.session_state: 
    st.session_state['authentication_status'] = None
if 'user_role' not in st.session_state: 
    st.session_state['user_role'] = None
if 'user_name' not in st.session_state: 
    st.session_state['user_name'] = None

def logout():
    st.session_state['authentication_status'] = None
    st.session_state['user_role'] = None
    st.session_state['user_name'] = None
    st.rerun()

# ==============================================================================
# TELA DE LOGIN
# ==============================================================================
def login_screen():
    st.markdown("""<style> [data-testid="stSidebar"] {display: none;} </style>""", unsafe_allow_html=True)
    c1, c2, c3 = st.columns([1, 2, 1])
    with c2:
        st.title("🏛️ Acesso ao Sistema DARE")
        st.markdown("---")
        with st.form("login_form"):
            username = st.text_input("Usuário").lower().strip()
            password = st.text_input("Senha", type="password")
            submit_button = st.form_submit_button("Entrar", type="primary", use_container_width=True)
            if submit_button:
                if username in USERS and USERS[username]["password"] == password:
                    st.session_state['authentication_status'] = True
                    st.session_state['user_role'] = USERS[username]["role"]
                    st.session_state['user_name'] = USERS[username]["name"]
                    st.toast(f"Bem-vindo, {st.session_state['user_name']}!", icon="✅")
                    time.sleep(0.5)
                    st.rerun()
                else: 
                    st.error("❌ Usuário ou senha incorretos.")

# ==============================================================================
# MAIN
# ==============================================================================
def main():
    if st.session_state['authentication_status'] is not True:
        login_screen()
        return

    # --- SIDEBAR UNIFICADA (Tudo abaixo do menu nativo) ---
    with st.sidebar:
        # 1. LOGO (Fica logo abaixo do menu)
        logo_path = os.path.join(ROOT_DIR, "assets", "logo.png")
        if os.path.exists(logo_path):
            # Um pequeno espaçamento antes do logo
            st.write("") 
            st.image(logo_path, use_column_width=True)
        else:
            st.markdown("## 🏛️ Sistema DARE")

        st.markdown("---")
        
        # 2. DADOS DO USUÁRIO
        st.caption("Usuário Conectado:")
        st.markdown(f"👤 **{st.session_state['user_name']}**")
        st.caption(f"Perfil: {st.session_state['user_role'].upper()}")

        st.markdown("---")
        
        # 3. AJUDA E LOGOUT
        st.info("👆 Utilize o menu acima para navegar.")
        if st.button("🚪 Sair", type="secondary", use_container_width=True):
            logout()

    # --- CONTEÚDO DA HOME ---
    st.title("Bem-vindo ao Sistema de Gestão de DAREs")
    st.markdown("---")
    if st.session_state['user_role'] == 'admin':
        st.success("Acesso: **Administrador**. Painéis gerenciais liberados.")
    else:
        st.info("Acesso: **Operador**. Pesquisa e cadastro liberados.")
    
    st.markdown("### Navegação Rápida")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("* **🔍 Pesquisa DARE**\n* **📝 Novo Cadastro**")
    with col2:
        if st.session_state['user_role'] == 'admin':
            st.markdown("* **🤖 Central de Automação**\n* **📊 Dashboard Gerencial**")

if __name__ == "__main__":
    main()