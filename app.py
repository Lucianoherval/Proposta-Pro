import streamlit as st
from gerador_orcamento import gerar_orcamento
import os
import tempfile
import urllib.parse
import pandas as pd
from datetime import datetime
import uuid
import hashlib
import psycopg2 # O nosso novo tradutor para a Nuvem!
from dotenv import load_dotenv

# Carregar variáveis de ambiente
load_dotenv()

# ==========================================
# SEGURANÇA: HASH DE SENHA
# ==========================================
def criptografar_senha(senha):
    return hashlib.sha256(senha.encode()).hexdigest()

# ==========================================
# CONEXÃO COM O SUPABASE (POSTGRESQL)
# ==========================================
DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    st.error("❌ ERRO CRÍTICO: Variável DATABASE_URL não encontrada! Configure o arquivo .env")
    st.stop()


@st.cache_resource
def iniciar_conexao():
    try:
        return psycopg2.connect(DATABASE_URL)
    except Exception as e:
        st.error(f"Erro ao conectar com o Supabase: {e}")
        st.stop()

conn = iniciar_conexao()
conn.autocommit = True # Faz as alterações salvarem sozinhas na nuvem
c = conn.cursor()

# Criação das tabelas no formato PostgreSQL
c.execute('''CREATE TABLE IF NOT EXISTS usuarios (
    id SERIAL PRIMARY KEY, 
    email TEXT UNIQUE, 
    senha TEXT, 
    data_cadastro TEXT,
    nome_empresa TEXT,
    telefone TEXT,
    cor_hex TEXT,
    logo BYTEA,
    plano TEXT DEFAULT 'Teste Gratis'
)''')

c.execute('CREATE TABLE IF NOT EXISTS clientes (id SERIAL PRIMARY KEY, usuario_id INTEGER, nome TEXT, telefone TEXT)')
c.execute('CREATE TABLE IF NOT EXISTS servicos (id SERIAL PRIMARY KEY, usuario_id INTEGER, descricao TEXT, preco REAL)')
c.execute('CREATE TABLE IF NOT EXISTS orcamentos (id SERIAL PRIMARY KEY, usuario_id INTEGER, data TEXT, cliente TEXT, valor_total REAL, status TEXT)')

# ==========================================
# FUNÇÕES DE BANCO DE DADOS (PANDAS + POSTGRES)
# ==========================================
def carregar_clientes(user_id):
    c.execute("SELECT id, nome, telefone FROM clientes WHERE usuario_id=%s", (user_id,))
    rows = c.fetchall()
    return pd.DataFrame(rows, columns=['id', 'nome', 'telefone']) if rows else pd.DataFrame(columns=['id', 'nome', 'telefone'])

def carregar_servicos(user_id):
    c.execute("SELECT id, descricao, preco FROM servicos WHERE usuario_id=%s", (user_id,))
    rows = c.fetchall()
    return pd.DataFrame(rows, columns=['id', 'descricao', 'preco']) if rows else pd.DataFrame(columns=['id', 'descricao', 'preco'])

def carregar_orcamentos(user_id):
    c.execute("SELECT id, data, cliente, valor_total, status FROM orcamentos WHERE usuario_id=%s ORDER BY id DESC", (user_id,))
    rows = c.fetchall()
    return pd.DataFrame(rows, columns=['id', 'data', 'cliente', 'valor_total', 'status']) if rows else pd.DataFrame(columns=['id', 'data', 'cliente', 'valor_total', 'status'])

def hex_to_rgb(hex_color):
    hex_color = hex_color.lstrip('#')
    return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))

# ==========================================
# CONTROLE DE SESSÃO (LOGIN)
# ==========================================
st.set_page_config(page_title="Orçamento Pro", page_icon="📄", layout="centered")

if 'logado' not in st.session_state:
    st.session_state.logado = False
    st.session_state.usuario_id = None

# ==========================================
# TELA DE LOGIN E CADASTRO
# ==========================================
if not st.session_state.logado:
    st.title("📄 Orçamento Pro")
    st.markdown("Bem-vindo ao melhor gerador de orçamentos para técnicos.")
    
    aba_login, aba_cadastro = st.tabs(["🔐 Entrar", "📝 Criar Conta Grátis"])
    
    with aba_login:
        with st.form("form_login"):
            email_login = st.text_input("Seu E-mail")
            senha_login = st.text_input("Sua Senha", type="password")
            btn_login = st.form_submit_button("Entrar no Sistema", width="stretch")
            
            if btn_login:
                senha_hash = criptografar_senha(senha_login)
                c.execute("SELECT id FROM usuarios WHERE email=%s AND senha=%s", (email_login, senha_hash))
                resultado = c.fetchone()
                
                if resultado:
                    st.session_state.logado = True
                    st.session_state.usuario_id = resultado[0]
                    st.success("Login realizado com sucesso! Carregando...")
                    st.rerun()
                else:
                    st.error("E-mail ou senha incorretos.")
                    
    with aba_cadastro:
        with st.form("form_cadastro"):
            novo_email = st.text_input("Digite seu E-mail")
            nova_senha = st.text_input("Crie uma Senha", type="password")
            btn_cadastro = st.form_submit_button("Criar Minha Conta", width="stretch")
            
            if btn_cadastro:
                if novo_email and nova_senha:
                    try:
                        senha_hash = criptografar_senha(nova_senha)
                        data_hoje = datetime.now().strftime("%d/%m/%Y")
                        c.execute("INSERT INTO usuarios (email, senha, data_cadastro, cor_hex, plano) VALUES (%s, %s, %s, %s, %s)", 
                                  (novo_email, senha_hash, data_hoje, '#0066CC', 'Teste Gratis'))
                        st.success("Conta criada com sucesso! Vá na aba 'Entrar' para fazer o login.")
                    except psycopg2.errors.UniqueViolation:
                        conn.rollback() # Limpa o erro do banco
                        st.error("Este e-mail já está cadastrado!")
                else:
                    st.warning("Preencha todos os campos.")

# ==========================================
# O APLICATIVO LOGADO
# ==========================================
else:
    USER_ID = st.session_state.usuario_id
    c.execute("SELECT email, nome_empresa, telefone, cor_hex, logo, plano FROM usuarios WHERE id=%s", (USER_ID,))
    dados_user = c.fetchone()
    
    user_email = dados_user[0]
    nome_padrao = dados_user[1] if dados_user[1] else ""
    tel_padrao = dados_user[2] if dados_user[2] else ""
    cor_padrao = dados_user[3] if dados_user[3] else "#0066CC"
    logo_padrao = dados_user[4] # Agora é lido da Nuvem
    plano_atual = dados_user[5]

    with st.sidebar:
        st.title("📄 Orçamento Pro")
        st.write(f"Logado: **{user_email}**")
        
        if plano_atual == "Profissional":
            st.success(f"💎 Plano: {plano_atual}")
        else:
            st.warning(f"⏳ Plano: {plano_atual}")
            
        st.divider()
        if st.button("🚪 Sair (Logout)", width="stretch"):
            st.session_state.logado = False
            st.session_state.usuario_id = None
            st.rerun()

    aba_dashboard, aba_orcamento, aba_clientes, aba_servicos, aba_perfil, aba_assinatura = st.tabs([
        "📊 Dashboard", "📝 Novo Orçamento", "👥 Clientes", "🛠️ Serviços", "⚙️ Perfil", "💎 Assinatura"
    ])

    # --- ABA ASSINATURA ---
    with aba_assinatura:
        st.header("Sua Assinatura")
        
        if plano_atual == "Teste Gratis":
            c.execute("SELECT count(*) FROM orcamentos WHERE usuario_id=%s", (USER_ID,))
            orcamentos_usados = c.fetchone()[0]
            limite = 5
            
            st.write("Você está no **Plano Grátis**. Veja o seu consumo atual:")
            progresso = orcamentos_usados / limite
            st.progress(progresso if progresso <= 1.0 else 1.0)
            st.write(f"**{orcamentos_usados} de {limite}** orçamentos gratuitos gerados.")
            
            if orcamentos_usados >= limite:
                st.error("⚠️ Seu limite acabou! Assine o plano Profissional para continuar gerando orçamentos.")
            
            st.divider()
            st.markdown("### 🚀 Evolua para o Profissional")
            st.markdown("✅ Orçamentos Ilimitados\n✅ Histórico e Dashboard\n✅ Acesso Multi-dispositivos")
            
            st.link_button("💳 Assinar via Mercado Pago (R$ 79,90/mês)", url="https://mercadopago.com.br", width="stretch")
            
            st.divider()
            st.markdown("<small>*Área de Teste do Desenvolvedor:*</small>", unsafe_allow_html=True)
            if st.button("🔧 [Simular Pagamento Recebido]"):
                c.execute("UPDATE usuarios SET plano='Profissional' WHERE id=%s", (USER_ID,))
                st.success("Pagamento confirmado! Bem-vindo ao plano Profissional.")
                st.rerun()
                
        else:
            st.success("🎉 Você é um usuário Profissional!")
            st.markdown("Obrigado por confiar no Orçamento Pro. Seus **orçamentos são ilimitados**.")
            st.button("Gerenciar Assinatura (Cancelar/Cartão)") 

    # --- ABA DASHBOARD ---
    with aba_dashboard:
        st.header("Visão Geral")
        df_orcamentos = carregar_orcamentos(USER_ID)
        
        if not df_orcamentos.empty:
            df_aprovados = df_orcamentos[df_orcamentos['status'].isin(['Aprovado', 'Concluído'])]
            total_gerado = df_aprovados['valor_total'].sum()
            qtd_orcamentos = len(df_orcamentos)
            
            col1, col2 = st.columns(2)
            col1.metric("💰 Faturamento (Aprovados)", f"R$ {total_gerado:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."))
            col2.metric("📄 Total de Orçamentos", qtd_orcamentos)
            
            st.divider()
            st.markdown("### 📋 Histórico")
            df_display = df_orcamentos[['id', 'data', 'cliente', 'valor_total', 'status']].copy()
            df_display['valor_total'] = df_display['valor_total'].apply(lambda x: f"R$ {x:.2f}")
            df_display = df_display.rename(columns={'id': 'Nº', 'data': 'Data', 'cliente': 'Cliente', 'valor_total': 'Valor', 'status': 'Status'})
            st.dataframe(df_display, width="stretch", hide_index=True)
            
            with st.expander("✅ Atualizar Status do Orçamento"):
                orc_atualizar = st.selectbox("Nº do Orçamento", df_orcamentos['id'].tolist(), key="sel_status")
                novo_status = st.selectbox("Novo Status", ["Pendente", "Aprovado", "Rejeitado", "Concluído"])
                if st.button("Salvar Status", width="stretch"):
                    c.execute("UPDATE orcamentos SET status=%s WHERE id=%s AND usuario_id=%s", (novo_status, orc_atualizar, USER_ID))
                    st.success("Status atualizado!")
                    st.rerun()
        else:
            st.info("Nenhum orçamento gerado ainda.")

    # --- ABA PERFIL ---
    with aba_perfil:
        st.header("Seus Dados na Plataforma")
        with st.form("form_perfil"):
            p_nome = st.text_input("Seu Nome ou Empresa", value=nome_padrao)
            p_tel = st.text_input("Seu WhatsApp de Contato", value=tel_padrao)
            p_cor = st.color_picker("Cor Principal dos PDFs", value=cor_padrao)
            
            st.divider()
            if logo_padrao:
                # O Postgres retorna a imagem como 'memoryview', precisamos converter para bytes
                st.image(bytes(logo_padrao), width=150, caption="Logo Atual")
            nova_logo = st.file_uploader("Trocar Logo (PNG/JPG)", type=["png", "jpg", "jpeg"])
            
            if st.form_submit_button("💾 Salvar Meu Perfil", width="stretch"):
                if nova_logo is not None:
                    c.execute("UPDATE usuarios SET nome_empresa=%s, telefone=%s, cor_hex=%s, logo=%s WHERE id=%s", 
                              (p_nome, p_tel, p_cor, psycopg2.Binary(nova_logo.getvalue()), USER_ID))
                else:
                    c.execute("UPDATE usuarios SET nome_empresa=%s, telefone=%s, cor_hex=%s WHERE id=%s", 
                              (p_nome, p_tel, p_cor, USER_ID))
                st.success("Perfil salvo!")
                st.rerun()

    # --- ABA CLIENTES ---
    with aba_clientes:
        st.header("Novo Cliente")
        with st.form("form_cliente"):
            novo_nome_cliente = st.text_input("Nome do Cliente")
            novo_telefone_cliente = st.text_input("WhatsApp (com DDD)")
            if st.form_submit_button("💾 Salvar Cliente", width="stretch") and novo_nome_cliente:
                c.execute("INSERT INTO clientes (usuario_id, nome, telefone) VALUES (%s, %s, %s)", (USER_ID, novo_nome_cliente, novo_telefone_cliente))
                st.success("Cliente salvo!")
                st.rerun()
                
        st.divider()
        df_clientes = carregar_clientes(USER_ID)
        if not df_clientes.empty:
            st.dataframe(df_clientes[['nome', 'telefone']], width="stretch", hide_index=True)
            with st.expander("🗑️ Excluir Cliente"):
                cliente_excluir = st.selectbox("Selecione o cliente", df_clientes['nome'].tolist())
                if st.button("Confirmar Exclusão"):
                    c.execute("DELETE FROM clientes WHERE nome=%s AND usuario_id=%s", (cliente_excluir, USER_ID))
                    st.rerun()

    # --- ABA SERVIÇOS ---
    with aba_servicos:
        st.header("Novo Serviço")
        with st.form("form_servico"):
            nova_desc_servico = st.text_input("Descrição do Serviço")
            novo_preco_servico = st.number_input("Preço Padrão (R$)", min_value=0.0, format="%.2f")
            if st.form_submit_button("💾 Salvar Serviço", width="stretch") and nova_desc_servico:
                c.execute("INSERT INTO servicos (usuario_id, descricao, preco) VALUES (%s, %s, %s)", (USER_ID, nova_desc_servico, novo_preco_servico))
                st.success("Serviço salvo!")
                st.rerun()
                
        st.divider()
        df_servicos = carregar_servicos(USER_ID)
        if not df_servicos.empty:
            st.dataframe(df_servicos[['descricao', 'preco']], width="stretch", hide_index=True)
            with st.expander("🗑️ Excluir Serviço"):
                servico_excluir = st.selectbox("Selecione o serviço", df_servicos['descricao'].tolist())
                if st.button("Confirmar Exclusão do Serviço"):
                    c.execute("DELETE FROM servicos WHERE descricao=%s AND usuario_id=%s", (servico_excluir, USER_ID))
                    st.rerun()

    # --- ABA ORÇAMENTO ---
    with aba_orcamento:
        if not nome_padrao:
            st.warning("⚠️ Vá na aba '⚙️ Perfil' e preencha o nome da sua empresa para sair no PDF.")

        lista_clientes = carregar_clientes(USER_ID)
        lista_nomes_clientes = lista_clientes['nome'].tolist() if not lista_clientes.empty else []
        lista_servicos = carregar_servicos(USER_ID)
        lista_nomes_servicos = lista_servicos['descricao'].tolist() if not lista_servicos.empty else []

        st.subheader("1. Selecione o Cliente")
        col1, col2 = st.columns([2, 1])
        with col1:
            cliente_selecionado = st.selectbox("Escolha um cliente salvo", ["-- Digitar Novo --"] + lista_nomes_clientes) if lista_nomes_clientes else "-- Digitar Novo --"
            cliente_nome = st.text_input("Ou digite o Nome do Cliente") if cliente_selecionado == "-- Digitar Novo --" else cliente_selecionado

        with col2:
            telefone_sugerido = lista_clientes.loc[lista_clientes['nome'] == cliente_selecionado, 'telefone'].values[0] if (cliente_selecionado != "-- Digitar Novo --" and not lista_clientes.empty) else ""
            cliente_whatsapp = st.text_input("WhatsApp do Cliente", value=telefone_sugerido)

        st.subheader("2. Adicionar Serviços")
        if 'itens' not in st.session_state:
            st.session_state.itens = [{"id": str(uuid.uuid4()), "descricao": "", "qtd": 1, "preco": 0.0}]

        if lista_nomes_servicos:
            col_cat1, col_cat2, col_cat3 = st.columns([3, 1, 1])
            with col_cat1:
                servico_selecionado = st.selectbox("Catálogo Rápido", ["-- Escolha um serviço --"] + lista_nomes_servicos)
            with col_cat2:
                qtd_catalogo = st.number_input("Qtd", min_value=1, value=1, key="qtd_cat")
            with col_cat3:
                st.write("") 
                st.write("")
                if st.button("➕ Inserir"):
                    if servico_selecionado != "-- Escolha um serviço --":
                        preco_sugerido = lista_servicos.loc[lista_servicos['descricao'] == servico_selecionado, 'preco'].values[0]
                        st.session_state.itens.append({"id": str(uuid.uuid4()), "descricao": servico_selecionado, "qtd": qtd_catalogo, "preco": float(preco_sugerido)})
                        st.rerun()

        def adicionar_item_manual():
            st.session_state.itens.append({"id": str(uuid.uuid4()), "descricao": "", "qtd": 1, "preco": 0.0})

        def remover_item(uid):
            if len(st.session_state.itens) > 1:
                st.session_state.itens = [item for item in st.session_state.itens if item["id"] != uid]

        h1, h2, h3, h4, h5 = st.columns([3, 1, 1.5, 1.5, 0.5])
        h1.markdown("<span style='font-size:12px;font-weight:bold'>Descrição</span>", unsafe_allow_html=True)
        h2.markdown("<span style='font-size:12px;font-weight:bold'>Qtd</span>", unsafe_allow_html=True)
        h3.markdown("<span style='font-size:12px;font-weight:bold'>Preço Unit.</span>", unsafe_allow_html=True)
        h4.markdown("<span style='font-size:12px;font-weight:bold'>Subtotal</span>", unsafe_allow_html=True)

        for i, item in enumerate(st.session_state.itens):
            uid = item['id'] 
            c1, c2, c3, c4, c5 = st.columns([3, 1, 1.5, 1.5, 0.5])
            with c1:
                item['descricao'] = st.text_input(f"desc_{uid}", value=item['descricao'], key=f"desc_{uid}", label_visibility="collapsed")
            with c2:
                item['qtd'] = st.number_input(f"qtd_{uid}", min_value=1, value=item['qtd'], key=f"qtd_{uid}", label_visibility="collapsed")
            with c3:
                item['preco'] = st.number_input(f"preco_{uid}", min_value=0.0, value=item['preco'], key=f"preco_{uid}", format="%.2f", label_visibility="collapsed")
            with c4:
                subtotal_tela = item['qtd'] * item['preco']
                st.markdown(f"<div style='padding: 8px 12px; background-color: #f3f4f6; border: 1px solid #e5e7eb; border-radius: 6px; color: #374151; font-size: 14px;'>R$ {subtotal_tela:.2f}</div>", unsafe_allow_html=True)
            with c5:
                st.button("🗑️", key=f"del_{uid}", on_click=remover_item, args=(uid,))

        st.button("➕ Adicionar Linha Manual", on_click=adicionar_item_manual)

        st.subheader("3. Condições Finais")
        col4, col5, col6, col7 = st.columns(4)
        with col4:
            desconto_aplicado = st.number_input("Desconto (%)", min_value=0, max_value=100, value=0)
        with col5:
            pagamento = st.selectbox("Pagamento", ["Pix ou Dinheiro", "Pix ou Cartão", "Cartão", "A combinar"], index=1)
        with col6:
            prazo = st.selectbox("Prazo", ["Imediato", "1 dia útil", "2 dias úteis", "5 dias úteis", "A combinar"], index=0)
        with col7:
            validade = st.selectbox("Validade", ["3 dias", "5 dias", "7 dias", "15 dias"], index=2)

        st.divider()
        if st.button("🚀 GERAR ORÇAMENTO AGORA", type="primary", width="stretch"):
            
            c.execute("SELECT count(*) FROM orcamentos WHERE usuario_id=%s", (USER_ID,))
            qtd_orcamentos_gerados = c.fetchone()[0]
            
            if plano_atual == "Teste Gratis" and qtd_orcamentos_gerados >= 5:
                st.error("🔒 **Limite Atingido!** Você já gerou seus 5 orçamentos gratuitos. Vá até a aba '💎 Assinatura' para liberar o acesso Ilimitado!")
            else:
                itens_validos = [item for item in st.session_state.itens if item['descricao'].strip() != ""]

                if not cliente_nome or len(itens_validos) == 0:
                    st.error("⚠️ Preencha o nome do cliente e adicione pelo menos um serviço válido.")
                else:
                    logo_path = None
                    if logo_padrao:
                        with tempfile.NamedTemporaryFile(delete=False, suffix=".png") as tmp_file:
                            tmp_file.write(bytes(logo_padrao))
                            logo_path = tmp_file.name

                    dados_finais = {
                        "prestador_nome": nome_padrao,
                        "prestador_contato": tel_padrao,
                        "cliente_nome": cliente_nome,
                        "itens": itens_validos,
                        "desconto": desconto_aplicado,
                        "validade": validade,
                        "prazo": prazo,
                        "pagamento": pagamento,
                        "logo_path": logo_path,
                        "cor_principal": hex_to_rgb(cor_padrao)
                    }
                    
                    try:
                        arquivo_pdf = gerar_orcamento(dados_finais)
                        total_bruto = sum(item['qtd'] * item['preco'] for item in itens_validos)
                        total_liquido = total_bruto - (total_bruto * (desconto_aplicado / 100))
                        
                        data_hoje = datetime.now().strftime("%d/%m/%Y")
                        c.execute("INSERT INTO orcamentos (usuario_id, data, cliente, valor_total, status) VALUES (%s, %s, %s, %s, %s)", (USER_ID, data_hoje, cliente_nome, total_liquido, 'Pendente'))
                        
                        st.success(f"✅ Orçamento gerado! ({qtd_orcamentos_gerados + 1}/5 gratuitos usados)")
                        
                        col_btn1, col_btn2 = st.columns(2)
                        with col_btn1:
                            with open(arquivo_pdf, "rb") as f:
                                st.download_button("⬇️ 1. BAIXAR PDF", data=f, file_name=arquivo_pdf, mime="application/pdf", width="stretch")
                        with col_btn2:
                            if cliente_whatsapp:
                                telefone_limpo = ''.join(filter(str.isdigit, cliente_whatsapp))
                                if not telefone_limpo.startswith("55") and len(telefone_limpo) > 9:
                                    telefone_limpo = "55" + telefone_limpo
                                msg = f"Olá, {cliente_nome}! Aqui é o(a) {nome_padrao}. Segue o orçamento. Qualquer dúvida estou à disposição!"
                                st.link_button("💬 2. ENVIAR ZAP", url=f"https://wa.me/{telefone_limpo}?text={urllib.parse.quote(msg)}", width="stretch")
                        
                        if logo_path and os.path.exists(logo_path):
                            os.remove(logo_path)
                    except Exception as e:
                        st.error(f"Erro ao gerar PDF: {e}")