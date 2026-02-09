import streamlit as st # type: ignore
import sys
import os
import time
import pandas as pd # type: ignore
import plotly.express as px # type: ignore # Importamos a biblioteca gráfica poderosa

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

# --- BLOCO DE CONTROLE DE ACESSO (SÓ ADMIN) ---
if st.session_state.get('user_role') != 'admin':
    st.error("⛔ Acesso Negado. Esta página é restrita a administradores.")
    st.stop()
# ----------------------------------------------

# --- SETUP DE CAMINHOS ---
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if ROOT_DIR not in sys.path:
    sys.path.append(ROOT_DIR)

# --- IMPORTS DO BACKEND ---
try:
    # Vamos reusar a função que traz tudo e processar com Pandas
    from core.utils.database_utils import obter_dataframe_completo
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

st.title("📊 Dashboard Gerencial")
st.markdown("---")

# ==============================================================================
# 1. CARREGAMENTO E PREPARAÇÃO DOS DADOS (ETAPA CRUCIAL)
# ==============================================================================
@st.cache_data(ttl=300) # Cache de 5 minutos para não pesar no banco
def carregar_dados_dashboard():
    df = obter_dataframe_completo()
    if not df.empty:
        # Converter colunas de data para datetime (ESSENCIAL PARA AGRUPAR POR TEMPO)
        df['DataPagamento'] = pd.to_datetime(df['DataPagamento'], errors='coerce')
        df['DataAtendimento'] = pd.to_datetime(df['DataAtendimento'], errors='coerce')
        # Garantir que Valor é numérico
        df['Valor'] = pd.to_numeric(df['Valor'], errors='coerce').fillna(0)
        # Garantir que Status é string e remover espaços
        df['Status'] = df['Status'].astype(str).str.strip()
        # Garantir Matricula como string
        df['Matricula'] = df['Matricula'].astype(str).str.strip().replace('.0', '', regex=False)
    return df

df_raw = carregar_dados_dashboard()

if df_raw.empty:
    st.warning("⚠️ Não há dados suficientes no banco para gerar o dashboard.")
    st.stop()

# ==============================================================================
# 2. INDICADORES TOPO (KPIs)
# ==============================================================================
st.subheader("Visão Geral")
kpi1, kpi2, kpi3, kpi4 = st.columns(4)

# Cálculos dos KPIs
total_registros = len(df_raw)
valor_total_arrecadado = df_raw['Valor'].sum()
# Contagem de pendentes
total_pendentes = df_raw[df_raw['Status'] == 'PENDENTE'].shape[0]
# Contagem de erros (assumindo que status com 'ERRO' no nome são problemas)
total_erros = df_raw[df_raw['Status'].str.contains('ERRO', case=False, na=False)].shape[0]

# Exibição dos Metrics
kpi1.metric("Total de DAREs", f"{total_registros:,}".replace(",", "."))
# Formatação brasileira de moeda manualmente (Streamlit ainda pena com isso nativo)
kpi2.metric("Arrecadação Total", "R$ {:,.2f}".format(valor_total_arrecadado).replace(",", "X").replace(".", ",").replace("X", "."))
kpi3.metric("Fila Pendente", total_pendentes, delta_color="off")
kpi4.metric("Registros com Erro", total_erros, delta_color="inverse") # Vermelho se aumentar

st.markdown("---")

# ==============================================================================
# 3. LINHA DO MEIO: STATUS (Pizza) e PERFORMANCE ATENDENTE (Barras)
# ==============================================================================
col_status, col_atendente = st.columns([2, 3])

with col_status:
    st.subheader("Distribuição por Status (%)")
    # Agrupa por status e conta
    df_status_count = df_raw['Status'].value_counts().reset_index()
    df_status_count.columns = ['Status', 'Quantidade']
    
    # Gráfico de Rosca (Donut Chart) com Plotly
    fig_status = px.pie(
        df_status_count, 
        values='Quantidade', 
        names='Status', 
        hole=0.4, # Faz o buraco no meio
        color_discrete_sequence=px.colors.qualitative.Set3 # Paleta de cores bonita
    )
    fig_status.update_traces(textposition='inside', textinfo='percent+label')
    fig_status.update_layout(showlegend=False, margin=dict(t=30, b=20, l=40, r=40), height=350)
    st.plotly_chart(fig_status, use_container_width=True)

with col_atendente:
    st.subheader("Volume por Atendente (Top 10)")
    # Agrupa por matrícula e conta
    df_att_count = df_raw['Matricula'].value_counts().reset_index().head(10)
    df_att_count.columns = ['Matricula', 'Quantidade']
    
    # Gráfico de Barras Horizontal
    fig_att = px.bar(
        df_att_count, 
        x='Quantidade', 
        y='Matricula', 
        orientation='h', # Horizontal
        text='Quantidade',
        color='Quantidade', # Cor muda com a quantidade
        color_continuous_scale='Blues'
    )
    fig_att.update_layout(
        yaxis={'categoryorder':'total ascending', 'tickformat': 'd'},
        xaxis={'tickformat': 'd'},
        showlegend=False, 
        height=350, 
        margin=dict(t=30, b=20, l=40, r=40)
    )
    fig_att.update_traces(hovertemplate='Matrícula: %{y}<br>Quantidade: %{x:d}<extra></extra>')
    st.plotly_chart(fig_att, use_container_width=True)

st.markdown("---")

# ==============================================================================
# 4. ANÁLISE TEMPORAL DINÂMICA (Arrecadação e Volume)
# ==============================================================================
st.subheader("📈 Análise Temporal Dinâmica")

# Seletor de Granularidade
filtro_tempo = st.radio(
    "Agrupar dados por:",
    ["Dia", "Mês", "Ano"],
    horizontal=True,
    index=1 # Começa selecionado "Mês"
)

# Dicionário para converter a escolha do usuário na regra de resampling do Pandas
# 'D' = Dia, 'ME' = Mês (Month End), 'YE' = Ano (Year End)
regra_resample = {"Dia": "D", "Mês": "ME", "Ano": "YE"}[filtro_tempo]
formato_data_grafico = {"Dia": "%d/%m/%Y", "Mês": "%m/%Y", "Ano": "%Y"}[filtro_tempo]

# --- PREPARAÇÃO DOS DADOS TEMPORAIS ---
# Usamos DataPagamento como referência temporal
df_tempo = df_raw.set_index('DataPagamento').copy()

# Resample (Agrupamento Temporal Mágico do Pandas)
# Calculamos duas coisas ao mesmo tempo: Soma do Valor e Contagem de Registros
df_agrupado = df_tempo.resample(regra_resample).agg({
    'Valor': 'sum',
    'ID': 'count'
}).rename(columns={'ID': 'Quantidade'})

# Remove períodos sem dados e formata a data para ficar bonita no gráfico
df_agrupado = df_agrupado[df_agrupado['Quantidade'] > 0].reset_index()
df_agrupado['PeriodoFormatado'] = df_agrupado['DataPagamento'].dt.strftime(formato_data_grafico)


# --- CRIAÇÃO DAS DUAS ABAS (Arrecadação e Volume) ---
tab_valor, tab_volume = st.tabs(["💰 Valor Arrecadado", "📦 Volume de Atendimentos"])

with tab_valor:
    st.caption(f"Evolução do valor arrecadado agrupado por {filtro_tempo.lower()}.")
    # Gráfico de Linha para Valores
    fig_valor = px.line(
        df_agrupado,
        x='PeriodoFormatado',
        y='Valor',
        markers=True, # Bolinhas na linha
        title=f"Arrecadação por {filtro_tempo}"
    )
    # Formata o eixo Y para dinheiro
    fig_valor.update_layout(
        yaxis_tickformat="R$.2f", 
        hovermode="x unified",
        separators=",.",
        margin=dict(t=30, b=20, l=40, r=40)
    )
    fig_valor.update_traces(hovertemplate='Período: %{x}<br>Valor Total: R$ %{y:.2f}<extra></extra>')
    st.plotly_chart(fig_valor, use_container_width=True)

with tab_volume:
    st.caption(f"Evolução da quantidade de DAREs agrupada por {filtro_tempo.lower()}.")
    # Gráfico de Barras para Volume
    fig_volume = px.bar(
        df_agrupado,
        x='PeriodoFormatado',
        y='Quantidade',
        title=f"Volume de DAREs por {filtro_tempo}",
        text='Quantidade' # Mostra o número em cima da barra
    )
    fig_volume.update_traces(textposition='outside')
    fig_volume.update_layout(hovermode="x unified")
    st.plotly_chart(fig_volume, use_container_width=True)