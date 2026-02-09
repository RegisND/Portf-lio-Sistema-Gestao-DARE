import streamlit as st # type: ignore
import sys
import os
import pandas as pd # type: ignore
import time
from datetime import date

# --- CONFIGURAÇÃO DA PÁGINA ---
st.set_page_config(layout="wide")

# ==============================================================================
# 🔒 CHECAGEM DE SEGURANÇA (Bloco padrão)
# ==============================================================================
if 'authentication_status' not in st.session_state or st.session_state['authentication_status'] is not True:
    st.warning("⚠️ Você precisa fazer login para acessar esta página.")
    st.info("Redirecionando para a tela de login...")
    time.sleep(2)
    st.switch_page("app.py")
    st.stop()

# ==============================================================================
# ⚡ SEGURANÇA V2: IDENTIFICANDO O PAPEL DO USUÁRIO
# ==============================================================================
# Criamos uma variável simples para verificar se é admin.
# Se o user_role não existir por algum motivo, assume que NÃO é admin por segurança.
is_admin = st.session_state.get('user_role') == 'admin'

# Se não for admin, mostramos um aviso discreto no topo
if not is_admin:
    st.caption("🔒 Modo de Visualização: Você está logado como Operador. Edição e exclusão estão desabilitadas.")
# ==============================================================================

# --- SETUP DE CAMINHOS ---
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if ROOT_DIR not in sys.path:
    sys.path.append(ROOT_DIR)

# --- IMPORTS DO BACKEND ---
try:
    from core.utils.database_utils import (
        obter_dataframe_completo, 
        atualizar_dado_generico, 
        excluir_registro_por_id,
        buscar_detalhes_atendente
    )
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
# LAYOUT DA PÁGINA
# ==============================================================================

st.title("🔍 Gestão de DAREs")
st.markdown("---")

# --- CARREGAMENTO DE DADOS ---
def carregar_dados_brutos():
    df = obter_dataframe_completo()
    if not df.empty:
        df['DataAtendimento'] = pd.to_datetime(df['DataAtendimento'], errors='coerce')
        df['DataPagamento'] = pd.to_datetime(df['DataPagamento'], errors='coerce')
        df['Ano'] = df['Ano'].astype(str).str.replace('.0', '', regex=False)
    return df

if st.button("🔄 Recarregar Dados"):
    st.rerun()

df_original = carregar_dados_brutos()

# ==============================================================================
# ÁREA DE FILTROS (Mantida igual)
# ==============================================================================
with st.expander("🔎 Filtros Avançados da Tabela", expanded=False):
    c_proc, c_dare, c_status, c_ano, c_matr = st.columns(5)
    with c_proc: 
        filtro_processo = st.text_input("Processo:")
    with c_dare: 
        filtro_dare = st.text_input("DARE:")
    with c_status: 
        lista = ["Todos"] + sorted(df_original['Status'].astype(str).unique().tolist()) if not df_original.empty else ["Todos"]
        filtro_status = st.selectbox("Status:", lista)
    with c_ano: 
        filtro_ano = st.text_input("Ano:")
    with c_matr: 
        filtro_matricula = st.text_input("Matrícula:")

    st.markdown("**Período de Atendimento:**")
    c_ini, c_fim = st.columns(2)
    min_date_allowed = date(2000, 1, 1)
    max_date_allowed = date.today()
    with c_ini:
        data_inicio = st.date_input("Início", value=None, min_value=min_date_allowed, max_value=max_date_allowed, format="DD/MM/YYYY")
    with c_fim:
        data_fim = st.date_input("Fim", value=None, min_value=min_date_allowed, max_value=max_date_allowed, format="DD/MM/YYYY")

# ==============================================================================
# PAINEL: CONSULTAR ATENDENTE (Mantido igual)
# ==============================================================================
st.markdown("---")
with st.expander("👤 Consultar Detalhes do Atendente", expanded=False):
    st.info("Digite a matrícula para visualizar a foto e os dados do colaborador.")
    c_busca, c_btn_busca = st.columns([3, 1])
    with c_busca: 
        matricula_busca = st.text_input("Digite a Matrícula para pesquisa:", placeholder="Ex: 12345")
    with c_btn_busca:
        st.write("") 
        st.write("")
        btn_pesquisar_atendente = st.button("🔍 Pesquisar", type="primary")

    if btn_pesquisar_atendente and matricula_busca:
        st.markdown("---")
        detalhes = buscar_detalhes_atendente(matricula_busca)
        nome_arquivo_foto = f"{str(matricula_busca).strip()}.jpg"
        caminho_foto_abs = os.path.join(ROOT_DIR, "assets", "photos", nome_arquivo_foto)
        foto_existe = os.path.exists(caminho_foto_abs)

        col_foto_grande, col_dados_atendente = st.columns([1, 2])
        with col_foto_grande:
            if foto_existe: 
                st.image(caminho_foto_abs, width=200, caption=f"Matrícula: {matricula_busca}")
            else: 
                st.markdown("<div style='display: flex; justify-content: center; align-items: center; height: 200px; width: 200px; background-color: #444; border-radius: 10px; border: 2px dashed #666;'><span style='font-size: 60px; color: #888;'>👤</span></div><p style='text-align: center; color: #888;'>Sem foto cadastrada</p>", unsafe_allow_html=True)
        with col_dados_atendente:
            if detalhes:
                st.subheader(detalhes.get('nome', 'Nome não encontrado'))
                st.markdown(f"**🏢 Unidade:** {detalhes.get('unidade', 'N/D')}")
                st.markdown(f"**⏰ Turno/Período:** {detalhes.get('turno', 'N/D')}")
                st.success("Dados carregados do banco de dados.")
            else:
                if matricula_busca == '99999': 
                    st.warning("### Atendente Fictício (Sistema)")
                else: 
                    st.error("### Matrícula não encontrada")

# ==============================================================================
# LÓGICA DE FILTRAGEM (Mantida igual)
# ==============================================================================
df_filtrado = df_original.copy()
if not df_filtrado.empty:
    if filtro_processo: 
        df_filtrado = df_filtrado[df_filtrado['Processo'].astype(str).str.contains(filtro_processo, case=False, na=False)]
    if filtro_dare: 
        df_filtrado = df_filtrado[df_filtrado['NumeroDARE'].astype(str).str.contains(filtro_dare, case=False, na=False)]
    if filtro_status != "Todos": 
        df_filtrado = df_filtrado[df_filtrado['Status'].astype(str) == filtro_status]
    if filtro_ano: 
        df_filtrado = df_filtrado[df_filtrado['Ano'].str.contains(filtro_ano, na=False)]
    if filtro_matricula: 
        df_filtrado = df_filtrado[df_filtrado['Matricula'].astype(str).str.contains(filtro_matricula, case=False, na=False)]
    if data_inicio: 
        df_filtrado = df_filtrado[df_filtrado['DataAtendimento'].dt.date >= data_inicio]
    if data_fim: 
        df_filtrado = df_filtrado[df_filtrado['DataAtendimento'].dt.date <= data_fim]

# ==============================================================================
# GRID (AGORA COM TRAVA DE SEGURANÇA!)
# ==============================================================================
st.markdown("---")
st.markdown("### 📋 Tabela de Registros")

# Mensagem dinâmica dependendo do papel
if is_admin:
    st.caption("💡 Dica: Clique duas vezes em uma célula para editar. Pressione Enter para salvar.")
else:
    st.caption("🔒 Visualização somente leitura.")

if df_filtrado.empty:
    st.info("Nenhum dado encontrado.")
else:
    column_config = {
        "ID": st.column_config.NumberColumn("ID", disabled=True, width="small"),
        "Processo": st.column_config.TextColumn("Processo", width="medium"),
        "Ano": st.column_config.TextColumn("Ano", width="small"),
        "NumeroDARE": st.column_config.TextColumn("DARE", width="medium"),
        "DataPagamento": st.column_config.DateColumn("Dt. Pagto", format="DD/MM/YYYY", width="medium"),
        "Valor": st.column_config.NumberColumn("Valor", format="R$ %.2f", min_value=0.0, step=0.01),
        "DataAtendimento": st.column_config.DateColumn("Dt. Atend.", format="DD/MM/YYYY", width="medium"),
        "Status": st.column_config.SelectboxColumn("Status", options=["PENDENTE", "APROVADO", "ERRO_DARE", "ERRO_DATA", "ENVIADO", "CONCLUÍDO"], width="medium"),
        "Matricula": st.column_config.TextColumn("Matrícula", width="small")
    }
    
    cols_order = ["ID", "Matricula", "Status", "Processo", "Ano", "NumeroDARE", "Valor", "DataPagamento", "DataAtendimento"]
    df_exibicao = df_filtrado[cols_order].copy()

    # ⚡ SEGURANÇA V2: O parâmetro 'disabled' trava a grid inteira se não for admin
    edicao = st.data_editor(
        df_exibicao,
        key="editor_dares",
        column_config=column_config,
        use_container_width=True,
        hide_index=True,
        height=600,
        # Se NÃO for admin, disabled vira True (trava tudo).
        # Se for admin, disabled vira False (libera, respeitando as configs das colunas)
        disabled=not is_admin 
    )

    # ⚡ SEGURANÇA V2: Botão salvar só aparece se for admin
    if is_admin:
        st.write("")
        if st.button("💾 Salvar Alterações Realizadas na Tabela"):
            mudancas = st.session_state["editor_dares"]["edited_rows"]
            if not mudancas: 
                st.warning("Nenhuma alteração detectada.")
            else:
                sucessos, erros = 0, 0
                progress_bar = st.progress(0)
                total_changes = len(mudancas)
                for i, (index_row, changes) in enumerate(mudancas.items()):
                    try:
                        linha_original = df_exibicao.iloc[index_row]
                        id_registro = int(linha_original['ID'])
                        for coluna, novo_valor in changes.items():
                            if atualizar_dado_generico(id_registro, coluna, novo_valor): 
                                sucessos += 1
                            else: 
                                erros += 1
                    except Exception: 
                        erros += 1
                    progress_bar.progress((i + 1) / total_changes)
                if erros == 0: 
                    st.success(f"✅ {sucessos} alterações salvas!")
                    st.rerun()
                else: 
                    st.warning(f"⚠️ {sucessos} sucessos, {erros} erros.")

# ==============================================================================
# ÁREA DE EXCLUSÃO (SÓ APARECE PARA ADMIN)
# ==============================================================================
# ⚡ SEGURANÇA V2: O bloco inteiro só é renderizado se for admin
if is_admin:
    st.markdown("---")
    with st.expander("🗑️ Área de Perigo: Excluir Registros"):
        st.warning("Atenção: A exclusão é irreversível.")
        c_del1, c_del2 = st.columns([1, 3])
        with c_del1: 
            id_para_excluir = st.number_input("ID para Excluir:", min_value=0, step=1)
        with c_del2:
            st.write("")
            st.write("")
            if st.button("❌ Excluir Definitivamente"):
                if id_para_excluir > 0 and id_para_excluir in df_original['ID'].values:
                    if excluir_registro_por_id(id_para_excluir): 
                        st.success("Excluído!")
                        st.rerun()
                    else: 
                        st.error("Erro ao excluir.")
                else: 
                    st.error("ID inválido.")