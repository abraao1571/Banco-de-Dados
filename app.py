import streamlit as st
import pandas as pd
from datetime import date, timedelta
from database import executar_consulta, executar_comando, executar_insert_retornando_id

st.set_page_config(page_title="Sistema Galeteria", page_icon="🍗", layout="wide")

# Inicializa o estado da sessão
if "usuario" not in st.session_state:
    st.session_state.usuario = None
if "cpf_primeiro_acesso" not in st.session_state:
    st.session_state.cpf_primeiro_acesso = None

if "carrinho" not in st.session_state:
    st.session_state.carrinho = []

for campo_cli in ["pdv_tel", "pdv_nome", "pdv_rua", "pdv_num", "pdv_bairro", "pdv_ref"]:
    if campo_cli not in st.session_state:
        st.session_state[campo_cli] = ""

def buscar_usuario_por_cpf(cpf):
    # 1. Verifica na tabela TI
    res_ti = executar_consulta("SELECT id_ti AS id, nome, cpf, senha, 'TI' AS perfil, 'ti' AS tabela, 'id_ti' AS col_id FROM ti WHERE cpf = %s AND ativo = TRUE", (cpf,))
    if res_ti:
        return res_ti[0]
    
    # 2. Verifica na tabela Atendente
    res_at = executar_consulta("SELECT id_atendente AS id, nome, cpf, senha, 'Atendente' AS perfil, 'atendente' AS tabela, 'id_atendente' AS col_id FROM atendente WHERE cpf = %s AND ativo = TRUE", (cpf,))
    if res_at:
        return res_at[0]
    
    # 3. Verifica na tabela Entregador
    res_ent = executar_consulta("SELECT id_entregador AS id, nome, cpf, senha, 'Entregador' AS perfil, 'entregador' AS tabela, 'id_entregador' AS col_id FROM entregador WHERE cpf = %s AND ativo = TRUE", (cpf,))
    if res_ent:
        return res_ent[0]
    
    return None

# ==============================================================================
# TELA DE LOGIN / PRIMEIRO ACESSO
# ==============================================================================
if st.session_state.usuario is None:
    col_esq, col_centro, col_dir = st.columns([1, 1.2, 1])
    with col_centro:
        st.title("🍗 Acesso ao Sistema")
        
        # Fluxo de criação de senha no primeiro acesso
        if st.session_state.cpf_primeiro_acesso:
            user_novo = st.session_state.cpf_primeiro_acesso
            st.info(f"Olá, **{user_novo['nome']}** ({user_novo['perfil']})! Crie sua senha de acesso.")
            with st.form("form_nova_senha"):
                nova_senha = st.text_input("Nova Senha", type="password")
                confirma_senha = st.text_input("Confirme a Senha", type="password")
                col_b1, col_b2 = st.columns(2)
                salvar = col_b1.form_submit_button("Salvar e Entrar", type="primary")
                voltar = col_b2.form_submit_button("Cancelar")
                
                if salvar:
                    if not nova_senha or nova_senha != confirma_senha:
                        st.error("As senhas não conferem ou estão em branco.")
                    else:
                        sql_upd = f"UPDATE {user_novo['tabela']} SET senha = %s WHERE {user_novo['col_id']} = %s"
                        executar_comando(sql_upd, (nova_senha, user_novo["id"]))
                        user_novo["senha"] = nova_senha
                        st.session_state.usuario = user_novo
                        st.session_state.cpf_primeiro_acesso = None
                        st.rerun()
                if voltar:
                    st.session_state.cpf_primeiro_acesso = None
                    st.rerun()
        
        # Fluxo normal de login
        else:
            with st.form("form_login"):
                cpf_input = st.text_input("CPF (ex: 000.000.000-00)")
                senha_input = st.text_input("Senha (deixe em branco se for seu 1º acesso)", type="password")
                entrar = st.form_submit_button("Entrar", type="primary")
                
                if entrar:
                    if not cpf_input:
                        st.warning("Digite seu CPF.")
                    else:
                        user = buscar_usuario_por_cpf(cpf_input.strip())
                        if not user:
                            st.error("CPF não encontrado ou usuário inativo. Solicite cadastro ao TI.")
                        elif user["senha"] is None or user["senha"] == "":
                            st.session_state.cpf_primeiro_acesso = user
                            st.rerun()
                        elif user["senha"] == senha_input:
                            st.session_state.usuario = user
                            st.rerun()
                        else:
                            st.error("Senha incorreta.")

# ==============================================================================
# SISTEMA LOGADO (MENUS POR PERFIL)
# ==============================================================================
else:
    user = st.session_state.usuario
    st.sidebar.title("🍗 Gestão Galeteria")
    st.sidebar.markdown(f"**Usuário:** {user['nome']}\n\n**Perfil:** `{user['perfil']}`")
    
    if st.sidebar.button("Sair / Trocar Usuário"):
        st.session_state.usuario = None
        st.rerun()
    st.sidebar.divider()

    # Define opções de menu conforme o cargo
    if user["perfil"] == "TI":
        opcoes_menu = [
            "Controle de Caixa",
            "Novo Pedido (PDV)",
            "Cozinha & Entregas",
            "Relatórios Gerenciais (TI)",
            "Cadastros (Gestão)"
        ]
    elif user["perfil"] == "Atendente":
        opcoes_menu = ["Controle de Caixa", "Novo Pedido (PDV)", "Cozinha & Entregas"]
    else:  # Entregador
        opcoes_menu = ["Controle de Caixa", "Minhas Entregas"]

    menu = st.sidebar.radio("Navegação", opcoes_menu)

    # --------------------------------------------------------------------------
    # MÓDULO 1: CONTROLE DE CAIXA (ABERTURA, MOVIMENTAÇÃO E FECHAMENTO)
    # --------------------------------------------------------------------------
    if menu == "Controle de Caixa":
        st.header("💰 Controle de Caixa")
        col1, col2 = st.columns([1.1, 1])

        with col1:
            if user["perfil"] == "TI":
                st.subheader("Supervisão de Caixas (TI)")
                st.info("Perfil TI: acompanhe os caixas abertos ao lado ou encerre algum caixa em aberto abaixo.")
                caixas_ti = executar_consulta("""
                    SELECT c.id_caixa, COALESCE(a.nome, e.nome) AS responsavel, c.valor_inicial, c.data_abertura
                    FROM caixa c
                    LEFT JOIN atendente a ON c.id_atendente = a.id_atendente
                    LEFT JOIN entregador e ON c.id_entregador = e.id_entregador
                    WHERE c.status = 'Aberto'
                """)
                if caixas_ti:
                    mapa_cx_ti = {f"Caixa #{c['id_caixa']} - {c['responsavel']}": c for c in caixas_ti}
                    sel_cx_ti = st.selectbox("Selecione o Caixa para Fechar", list(mapa_cx_ti.keys()))
                    cx_obj = mapa_cx_ti[sel_cx_ti]

                    # Calcula totais do caixa selecionado
                    res_pag = executar_consulta(
                        "SELECT forma, COALESCE(SUM(valor), 0) AS total FROM pagamento WHERE id_caixa = %s AND status = 'Pago' GROUP BY forma",
                        (cx_obj["id_caixa"],)
                    )
                    total_vendas = sum(float(p["total"]) for p in res_pag) if res_pag else 0.0
                    esperado = float(cx_obj["valor_inicial"]) + total_vendas

                    st.markdown(f"- **Troco Inicial:** R$ {float(cx_obj['valor_inicial']):.2f}")
                    st.markdown(f"- **Total Recebido (Pago):** R$ {total_vendas:.2f}")
                    st.markdown(f"- **Saldo Esperado:** R$ {esperado:.2f}")
                    if res_pag:
                        st.dataframe(pd.DataFrame(res_pag), use_container_width=True, hide_index=True)

                    val_inf = st.number_input("Valor Conferido no Fechamento (R$)", min_value=0.0, value=esperado, step=5.0, format="%.2f")
                    if st.button("🔒 Encerrar Caixa Selecionado", type="primary"):
                        executar_comando(
                            "UPDATE caixa SET status = 'Fechado', data_fechamento = NOW(), valor_fechamento_informado = %s WHERE id_caixa = %s",
                            (val_inf, cx_obj["id_caixa"])
                        )
                        st.success(f"Caixa #{cx_obj['id_caixa']} fechado com sucesso!")
                        st.rerun()

            else:
                coluna_fk = "id_atendente" if user["perfil"] == "Atendente" else "id_entregador"
                caixa_existente = executar_consulta(
                    f"SELECT id_caixa, data_abertura, valor_inicial FROM caixa WHERE {coluna_fk} = %s AND status = 'Aberto'",
                    (user["id"],)
                )

                # --- SE JÁ TEM CAIXA ABERTO: MOSTRA RESUMO E FECHAMENTO ---
                if caixa_existente:
                    cx = caixa_existente[0]
                    id_cx = cx["id_caixa"]
                    st.subheader(f"Fechar Caixa #{id_cx}")
                    st.caption(f"Aberto em: {cx['data_abertura']}")

                    # Busca vendas pagas vinculadas a este caixa
                    pagamentos_cx = executar_consulta(
                        "SELECT forma, COUNT(*) AS qtd, COALESCE(SUM(valor), 0) AS total FROM pagamento WHERE id_caixa = %s AND status = 'Pago' GROUP BY forma",
                        (id_cx,)
                    )
                    # Busca sangrias / suprimentos
                    movs_cx = executar_consulta(
                        "SELECT tipo, COALESCE(SUM(valor), 0) AS total FROM movimentacao_caixa WHERE id_caixa = %s GROUP BY tipo",
                        (id_cx,)
                    )

                    total_vendas = sum(float(p["total"]) for p in pagamentos_cx) if pagamentos_cx else 0.0
                    suprimentos = sum(float(m["total"]) for m in movs_cx if m["tipo"] == "Suprimento") if movs_cx else 0.0
                    sangrias = sum(float(m["total"]) for m in movs_cx if m["tipo"] == "Sangria") if movs_cx else 0.0
                    saldo_esperado = float(cx["valor_inicial"]) + total_vendas + suprimentos - sangrias

                    m1, m2, m3 = st.columns(3)
                    m1.metric("Troco Inicial", f"R$ {float(cx['valor_inicial']):.2f}")
                    m2.metric("Vendas Pagas", f"R$ {total_vendas:.2f}")
                    m3.metric("Saldo Esperado", f"R$ {saldo_esperado:.2f}")

                    if pagamentos_cx:
                        st.markdown("**Resumo por Forma de Pagamento:**")
                        st.dataframe(pd.DataFrame(pagamentos_cx), use_container_width=True, hide_index=True)

                    with st.expander("➕ Registrar Sangria ou Suprimento"):
                        with st.form("form_mov_caixa", clear_on_submit=True):
                            tipo_mov = st.selectbox("Tipo", ["Sangria", "Suprimento"])
                            val_mov = st.number_input("Valor (R$)", min_value=0.01, step=5.0, format="%.2f")
                            motivo_mov = st.text_input("Motivo (ex: Compra de gelo, Troco extra)")
                            if st.form_submit_button("Registrar Movimentação"):
                                executar_comando(
                                    "INSERT INTO movimentacao_caixa (id_caixa, tipo, valor, motivo) VALUES (%s, %s, %s, %s)",
                                    (id_cx, tipo_mov, val_mov, motivo_mov.strip())
                                )
                                st.success(f"{tipo_mov} registrada!")
                                st.rerun()

                    st.divider()
                    valor_informado = st.number_input(
                        "Valor Total Contado no Fechamento (Gaveta + Maquininha) (R$)",
                        min_value=0.0,
                        step=5.0,
                        format="%.2f"
                    )
                    diferenca = valor_informado - saldo_esperado
                    if valor_informado > 0:
                        if abs(diferenca) < 0.01:
                            st.success("✅ Caixa batendo exato!")
                        elif diferenca > 0:
                            st.info(f"📈 Sobra de caixa: +R$ {diferenca:.2f}")
                        else:
                            st.warning(f"📉 Falta no caixa: -R$ {abs(diferenca):.2f}")

                    senha_ti_autorizacao = st.text_input(
                        "🔑 Senha do TI / Gerência para autorizar o fechamento",
                        type="password",
                        key=f"senha_ti_fechamento_{id_cx}"
                    )

                    if st.button("🔒 Confirmar Fechamento de Caixa", type="primary", use_container_width=True):
                        if not senha_ti_autorizacao:
                            st.error("Informe a senha do TI para autorizar o fechamento do caixa.")
                        else:
                            autorizado_ti = executar_consulta(
                                "SELECT id_ti, nome FROM ti WHERE senha = %s AND ativo = TRUE",
                                (senha_ti_autorizacao,)
                            )
                            if not autorizado_ti:
                                st.error("❌ Senha de TI inválida ou administrador inativo. Fechamento bloqueado.")
                            else:
                                nome_ti_aut = autorizado_ti[0]["nome"]
                                id_ti_aut = autorizado_ti[0]["id_ti"]

                                # 1. Grava o registro de auditoria no histórico do caixa
                                executar_comando(
                                    "INSERT INTO movimentacao_caixa (id_caixa, tipo, valor, motivo) VALUES (%s, %s, %s, %s)",
                                    (id_cx, "Autorizacao", 0.00, f"Fechamento autorizado por TI: {nome_ti_aut} (ID #{id_ti_aut})")
                                )

                                # 2. Encerra o caixa
                                executar_comando(
                                    "UPDATE caixa SET status = 'Fechado', data_fechamento = NOW(), valor_fechamento_informado = %s WHERE id_caixa = %s",
                                    (valor_informado, id_cx)
                                )
                                st.success(f"Caixa #{id_cx} fechado com sucesso! (Autorizado por TI: {nome_ti_aut})")
                                st.rerun()
                # --- SE NÃO TEM CAIXA ABERTO: MOSTRA ABERTURA ---
                else:
                    st.subheader("Abrir Meu Caixa")
                    valor_inicial = st.number_input("Valor Inicial / Troco (R$)", min_value=0.0, step=5.0, format="%.2f")
                    if st.button("Confirmar Abertura de Caixa", type="primary"):
                        sql_cx = f"INSERT INTO caixa ({coluna_fk}, valor_inicial, status) VALUES (%s, %s, 'Aberto')"
                        executar_comando(sql_cx, (user["id"], valor_inicial))
                        st.success("Caixa aberto com sucesso!")
                        st.rerun()

        with col2:
            st.subheader("Caixas Abertos no Momento")
            sql_abertos = """
                SELECT c.id_caixa,
                       COALESCE(a.nome, e.nome) AS responsavel,
                       CASE WHEN c.id_atendente IS NOT NULL THEN 'Atendente' ELSE 'Entregador' END AS perfil,
                       c.data_abertura,
                       c.valor_inicial
                FROM caixa c
                LEFT JOIN atendente a ON c.id_atendente = a.id_atendente
                LEFT JOIN entregador e ON c.id_entregador = e.id_entregador
                WHERE c.status = 'Aberto'
            """
            abertos = executar_consulta(sql_abertos)
            if abertos:
                st.dataframe(pd.DataFrame(abertos), use_container_width=True, hide_index=True)
            else:
                st.info("Nenhum caixa aberto no momento.")

            st.divider()
            st.subheader("Últimos Caixas Fechados e Auditoria")
            sql_fechados = """
                SELECT c.id_caixa,
                       COALESCE(a.nome, e.nome) AS responsavel,
                       c.data_fechamento,
                       c.valor_inicial,
                       c.valor_fechamento_informado,
                       (SELECT m.motivo 
                        FROM movimentacao_caixa m 
                        WHERE m.id_caixa = c.id_caixa AND m.tipo = 'Autorizacao' 
                        ORDER BY m.data_hora DESC LIMIT 1) AS auditoria_ti
                FROM caixa c
                LEFT JOIN atendente a ON c.id_atendente = a.id_atendente
                LEFT JOIN entregador e ON c.id_entregador = e.id_entregador
                WHERE c.status = 'Fechado'
                ORDER BY c.data_fechamento DESC
                LIMIT 5
            """
            fechados = executar_consulta(sql_fechados)
            if fechados:
                st.dataframe(pd.DataFrame(fechados), use_container_width=True, hide_index=True)
            else:
                st.caption("Nenhum caixa fechado registrado ainda.")

            with st.expander("📋 Ver Log Detalhado de Movimentações (Sangrias / Suprimentos / Autorizações)"):
                sql_log = """
                    SELECT id_movimentacao, id_caixa, tipo, valor, motivo, data_hora
                    FROM movimentacao_caixa
                    ORDER BY data_hora DESC
                    LIMIT 20
                """
                logs = executar_consulta(sql_log)
                if logs:
                    st.dataframe(pd.DataFrame(logs), use_container_width=True, hide_index=True)
                else:
                    st.caption("Nenhuma movimentação registrada ainda.")

    # --------------------------------------------------------------------------
    # MÓDULO 4: CADASTROS (EXCLUSIVO TI)
    # --------------------------------------------------------------------------
# --------------------------------------------------------------------------
    # MÓDULO 4: CADASTROS (EXCLUSIVO TI)
    # --------------------------------------------------------------------------
    elif menu == "Cadastros (Gestão)":
        st.header("🛠️ Gestão e Cadastros (TI)")
        aba1, aba2, aba3, aba4 = st.tabs(["Atendentes", "Entregadores", "Equipe TI", "Cardápio (Produtos)"])

        with aba1:
            with st.form("form_atendente", clear_on_submit=True):
                nome = st.text_input("Nome Completo")
                cpf = st.text_input("CPF (ex: 000.000.000-00)")
                telefone = st.text_input("Telefone")
                if st.form_submit_button("Cadastrar Atendente"):
                    if nome and cpf:
                        try:
                            executar_comando("INSERT INTO atendente (nome, cpf, telefone) VALUES (%s, %s, %s)", (nome, cpf.strip(), telefone))
                            st.success("Atendente cadastrado! No primeiro acesso ele criará a própria senha.")
                        except Exception as err:
                            st.error(f"Erro: {err}")
                    else:
                        st.warning("Preencha nome e CPF.")
            dados_at = executar_consulta("SELECT id_atendente, nome, cpf, telefone, IF(senha IS NULL, 'Pendente 1º Acesso', 'Ativa') AS status_senha, ativo FROM atendente")
            if dados_at:
                st.dataframe(pd.DataFrame(dados_at), use_container_width=True, hide_index=True)

        with aba2:
            with st.form("form_entregador", clear_on_submit=True):
                nome_ent = st.text_input("Nome do Entregador")
                cpf_ent = st.text_input("CPF (ex: 000.000.000-00)")
                tel_ent = st.text_input("Telefone")
                placa = st.text_input("Placa do Veículo")
                if st.form_submit_button("Cadastrar Entregador"):
                    if nome_ent and cpf_ent and tel_ent:
                        try:
                            executar_comando("INSERT INTO entregador (nome, cpf, telefone, placa_veiculo) VALUES (%s, %s, %s, %s)", (nome_ent, cpf_ent.strip(), tel_ent, placa))
                            st.success("Entregador cadastrado! No primeiro acesso ele criará a própria senha.")
                        except Exception as err:
                            st.error(f"Erro: {err}")
                    else:
                        st.warning("Preencha nome, CPF e telefone.")
            dados_ent = executar_consulta("SELECT id_entregador, nome, cpf, telefone, placa_veiculo, IF(senha IS NULL, 'Pendente 1º Acesso', 'Ativa') AS status_senha, ativo FROM entregador")
            if dados_ent:
                st.dataframe(pd.DataFrame(dados_ent), use_container_width=True, hide_index=True)

        with aba3:
            with st.form("form_ti", clear_on_submit=True):
                nome_ti = st.text_input("Nome do Administrador TI")
                cpf_ti = st.text_input("CPF (ex: 000.000.000-00)")
                if st.form_submit_button("Cadastrar Novo TI"):
                    if nome_ti and cpf_ti:
                        try:
                            executar_comando("INSERT INTO ti (nome, cpf) VALUES (%s, %s)", (nome_ti, cpf_ti.strip()))
                            st.success("Usuário TI cadastrado!")
                        except Exception as err:
                            st.error(f"Erro: {err}")
            dados_ti = executar_consulta("SELECT id_ti, nome, cpf, IF(senha IS NULL, 'Pendente 1º Acesso', 'Ativa') AS status_senha, ativo FROM ti")
            if dados_ti:
                st.dataframe(pd.DataFrame(dados_ti), use_container_width=True, hide_index=True)

        with aba4:
            col_cat, col_prod = st.columns([1, 2])
            
            # Cadastro rápido de Categoria (ex: Galetos, Acompanhamentos, Bebidas)
            with col_cat:
                st.subheader("1. Nova Categoria")
                with st.form("form_categoria", clear_on_submit=True):
                    nome_cat = st.text_input("Nome da Categoria (ex: Galetos, Bebidas)")
                    if st.form_submit_button("Salvar Categoria"):
                        if nome_cat:
                            try:
                                executar_comando("INSERT INTO categoria (nome) VALUES (%s)", (nome_cat.strip(),))
                                st.success("Categoria salva!")
                                st.rerun()
                            except Exception as err:
                                st.error(f"Erro: {err}")
                        else:
                            st.warning("Informe o nome da categoria.")

            # Cadastro de Produto vinculado à Categoria
            with col_prod:
                st.subheader("2. Novo Produto")
                categorias = executar_consulta("SELECT id_categoria, nome FROM categoria")
                if categorias:
                    mapa_cat = {c["nome"]: c["id_categoria"] for c in categorias}
                    with st.form("form_produto", clear_on_submit=True):
                        cat_escolhida = st.selectbox("Categoria", list(mapa_cat.keys()))
                        nome_prod = st.text_input("Nome do Produto (ex: Galeto Completo na Brasa)")
                        desc_prod = st.text_input("Descrição / Acompanhamentos")
                        preco_prod = st.number_input("Preço (R$)", min_value=0.0, step=1.0, format="%.2f")
                        if st.form_submit_button("Cadastrar Produto", type="primary"):
                            if nome_prod and preco_prod > 0:
                                try:
                                    executar_comando(
                                        "INSERT INTO produto (id_categoria, nome, descricao, preco_unitario) VALUES (%s, %s, %s, %s)",
                                        (mapa_cat[cat_escolhida], nome_prod.strip(), desc_prod.strip(), preco_prod)
                                    )
                                    st.success("Produto cadastrado no cardápio!")
                                except Exception as err:
                                    st.error(f"Erro: {err}")
                            else:
                                st.warning("Preencha o nome e um preço maior que zero.")
                else:
                    st.info("Cadastre primeiro uma categoria ao lado para liberar o cadastro de produtos.")

            st.divider()
            st.subheader("Itens Cadastrados no Cardápio")
            sql_prod = """
                SELECT p.id_produto, c.nome AS categoria, p.nome AS produto, p.descricao, p.preco_unitario, p.disponivel
                FROM produto p
                JOIN categoria c ON p.id_categoria = c.id_categoria
                ORDER BY c.nome, p.nome
            """
            dados_prod = executar_consulta(sql_prod)
            if dados_prod:
                st.dataframe(pd.DataFrame(dados_prod), use_container_width=True, hide_index=True)

                st.divider()
                st.subheader("✏️ Alterar Preço ou Disponibilidade")
                mapa_edit = {
                    f"#{p['id_produto']} - {p['produto']} (Atual: R$ {float(p['preco_unitario']):.2f})": p
                    for p in dados_prod
                }
                prod_edit_label = st.selectbox("Selecione o produto para editar", list(mapa_edit.keys()))
                prod_sel = mapa_edit[prod_edit_label]

                with st.form("form_editar_produto"):
                    col_e1, col_e2, col_e3 = st.columns([1, 2, 1])
                    novo_preco = col_e1.number_input(
                        "Novo Preço (R$)",
                        min_value=0.01,
                        value=float(prod_sel["preco_unitario"]),
                        step=1.0,
                        format="%.2f"
                    )
                    nova_desc = col_e2.text_input(
                        "Descrição",
                        value=prod_sel["descricao"] if prod_sel["descricao"] else ""
                    )
                    novo_disp = col_e3.checkbox(
                        "Disponível para venda",
                        value=bool(prod_sel["disponivel"])
                    )

                    if st.form_submit_button("💾 Salvar Alterações", type="primary"):
                        try:
                            executar_comando(
                                """UPDATE produto 
                                   SET preco_unitario = %s, descricao = %s, disponivel = %s 
                                   WHERE id_produto = %s""",
                                (novo_preco, nova_desc.strip(), 1 if novo_disp else 0, prod_sel["id_produto"])
                            )
                            st.success(f"Produto '{prod_sel['produto']}' atualizado com sucesso!")
                            st.rerun()
                        except Exception as err:
                            st.error(f"Erro ao atualizar produto: {err}")
            else:
                st.info("Nenhum produto cadastrado ainda.")

# --------------------------------------------------------------------------
    # MÓDULO 2: NOVO PEDIDO (PDV)
    # --------------------------------------------------------------------------
    elif menu == "Novo Pedido (PDV)":
        st.header("🛒 Novo Pedido (PDV)")

        # 1. Identifica o caixa ativo para vincular o pagamento
        caixa_ativo = None
        if user["perfil"] == "Atendente":
            res_cx = executar_consulta(
                "SELECT id_caixa FROM caixa WHERE id_atendente = %s AND status = 'Aberto'",
                (user["id"],)
            )
            if res_cx:
                caixa_ativo = res_cx[0]["id_caixa"]
            else:
                st.error("⚠️ Você precisa abrir o seu caixa na aba 'Controle de Caixa' antes de registrar pedidos.")
                st.stop()
        elif user["perfil"] == "TI":
            caixas_abertos = executar_consulta(
                "SELECT c.id_caixa, COALESCE(a.nome, 'Sem atendente') AS nome FROM caixa c LEFT JOIN atendente a ON c.id_atendente = a.id_atendente WHERE c.status = 'Aberto'"
            )
            if caixas_abertos:
                opcoes_cx = {f"Caixa #{c['id_caixa']} ({c['nome']})": c["id_caixa"] for c in caixas_abertos}
                cx_sel = st.selectbox("Modo TI — Vincular venda ao caixa:", list(opcoes_cx.keys()))
                caixa_ativo = opcoes_cx[cx_sel]
            else:
                st.warning("Nenhum caixa aberto no momento. Abra um caixa com perfil de Atendente para registrar vendas.")
                st.stop()

        col_produtos, col_resumo = st.columns([1.3, 1])

# --- COLUNA ESQUERDA: SELEÇÃO DE PRODUTOS ---
        with col_produtos:
            st.subheader("1. Adicionar Itens ao Carrinho")
            produtos = executar_consulta("""
                SELECT p.id_produto, p.nome, p.descricao, p.preco_unitario, c.nome AS categoria
                FROM produto p
                JOIN categoria c ON p.id_categoria = c.id_categoria
                WHERE p.disponivel = 1
                ORDER BY c.nome, p.nome
            """)
            if not produtos:
                st.info("Nenhum produto disponível cadastrado.")
            else:
                # Extrai categorias únicas disponíveis e cria filtro rápido
                categorias_disp = ["Todas as Categorias"] + sorted(list({p["categoria"] for p in produtos}))
                cat_filtro = st.selectbox("Filtrar por Categoria", categorias_disp)

                if cat_filtro != "Todas as Categorias":
                    produtos_filtrados = [p for p in produtos if p["categoria"] == cat_filtro]
                    mapa_prod = {
                        f"{p['nome']} — R$ {float(p['preco_unitario']):.2f}": p
                        for p in produtos_filtrados
                    }
                else:
                    mapa_prod = {
                        f"[{p['categoria']}] {p['nome']} — R$ {float(p['preco_unitario']):.2f}": p
                        for p in produtos
                    }

                prod_escolhido_label = st.selectbox("Selecione o Produto", list(mapa_prod.keys()))
                prod_obj = mapa_prod[prod_escolhido_label]
                if prod_obj.get("descricao"):
                    st.caption(f"Descrição: {prod_obj['descricao']}")

                c_qtd, c_btn = st.columns([1, 2])
                qtd = c_qtd.number_input("Quantidade", min_value=1, value=1, step=1)
                if c_btn.button("➕ Adicionar ao Pedido", use_container_width=True):
                    # Se o item já está no carrinho, soma a quantidade
                    encontrado = False
                    for item in st.session_state.carrinho:
                        if item["id_produto"] == prod_obj["id_produto"]:
                            item["quantidade"] += qtd
                            encontrado = True
                            break
                    if not encontrado:
                        st.session_state.carrinho.append({
                            "id_produto": prod_obj["id_produto"],
                            "nome": prod_obj["nome"],
                            "quantidade": qtd,
                            "preco_unitario": float(prod_obj["preco_unitario"])
                        })
                    st.rerun()

            st.divider()
            st.subheader("Itens no Carrinho")
            if st.session_state.carrinho:
                df_cart = pd.DataFrame(st.session_state.carrinho)
                df_cart["subtotal"] = df_cart["quantidade"] * df_cart["preco_unitario"]
                st.dataframe(
                    df_cart[["nome", "quantidade", "preco_unitario", "subtotal"]],
                    use_container_width=True,
                    hide_index=True
                )
                if st.button("🗑️ Limpar Carrinho"):
                    st.session_state.carrinho = []
                    st.rerun()
            else:
                st.info("O carrinho está vazio.")

        # --- COLUNA DIREITA: CLIENTE, ENTREGA E PAGAMENTO ---
        with col_resumo:
            st.subheader("2. Dados do Pedido e Pagamento")
            tipo_pedido = st.radio("Tipo de Atendimento", ["Balcão", "Retirada", "Delivery"], horizontal=True)
            origem_pedido = st.selectbox("Origem", ["Presencial", "WhatsApp", "Telefone", "iFood"])

            observacao_pedido = st.text_area(
                "📝 Observação do Pedido (Opcional)",
                placeholder="Ex: Galeto bem passado, sem cebola, mandar talheres...",
                height=70
            )

            id_cliente_sel = None
            id_endereco_sel = None
            taxa_entrega = 0.0

            if tipo_pedido in ["Delivery", "Retirada"]:
                with st.expander("Cliente e Endereço", expanded=(tipo_pedido == "Delivery")):
                    c_tel, c_busca = st.columns([2, 1])
                    tel_busca = c_tel.text_input("Telefone do Cliente", key="pdv_tel")
                    c_busca.markdown("<br>", unsafe_allow_html=True)

                    if c_busca.button("🔍 Buscar", use_container_width=True):
                        tel_limpo = st.session_state.pdv_tel.strip()
                        if not tel_limpo:
                            st.warning("Digite o telefone para buscar.")
                        else:
                            cli_db = executar_consulta(
                                "SELECT id_cliente, nome FROM cliente WHERE telefone = %s",
                                (tel_limpo,)
                            )
                            if cli_db:
                                st.session_state.pdv_nome = cli_db[0]["nome"]
                                end_db = executar_consulta(
                                    """SELECT rua, numero, bairro, ponto_referencia 
                                       FROM endereco 
                                       WHERE id_cliente = %s 
                                       ORDER BY principal DESC, id_endereco DESC LIMIT 1""",
                                    (cli_db[0]["id_cliente"],)
                                )
                                if end_db:
                                    st.session_state.pdv_rua = end_db[0]["rua"] or ""
                                    st.session_state.pdv_num = end_db[0]["numero"] or ""
                                    st.session_state.pdv_bairro = end_db[0]["bairro"] or ""
                                    st.session_state.pdv_ref = end_db[0]["ponto_referencia"] or ""
                                else:
                                    st.session_state.pdv_rua = ""
                                    st.session_state.pdv_num = ""
                                    st.session_state.pdv_bairro = ""
                                    st.session_state.pdv_ref = ""
                                st.success(f"Cliente encontrado: {cli_db[0]['nome']}")
                            else:
                                st.session_state.pdv_nome = ""
                                st.session_state.pdv_rua = ""
                                st.session_state.pdv_num = ""
                                st.session_state.pdv_bairro = ""
                                st.session_state.pdv_ref = ""
                                st.info("Cliente não encontrado. Preencha os dados abaixo para cadastrar.")

                    nome_cli = st.text_input("Nome do Cliente", key="pdv_nome")
                    if tipo_pedido == "Delivery":
                        rua = st.text_input("Rua / Avenida", key="pdv_rua")
                        numero = st.text_input("Número", key="pdv_num")
                        bairro = st.text_input("Bairro", key="pdv_bairro")
                        referencia = st.text_input("Ponto de Referência", key="pdv_ref")
                        taxa_entrega = st.number_input("Taxa de Entrega (R$)", min_value=0.0, value=5.0, step=1.0)

            subtotal_itens = sum(i["quantidade"] * i["preco_unitario"] for i in st.session_state.carrinho)
            valor_total = subtotal_itens + taxa_entrega

            st.markdown(f"### Total a Pagar: **R$ {valor_total:.2f}**")

            forma_pag = st.selectbox("Forma de Pagamento", ["PIX (Maquininha)", "Dinheiro", "Cartão de Crédito", "Cartão de Débito"])
            status_pag = st.selectbox("Status do Pagamento", ["Pago", "Pendente (Pagar na Entrega)"])
            troco_para = 0.0
            if forma_pag == "Dinheiro":
                troco_para = st.number_input("Troco para quanto? (R$)", min_value=0.0, step=5.0)
            elif forma_pag == "PIX (Maquininha)":
                st.info("📲 **Observação:** Pagamento via PIX gerado diretamente na maquininha (levar maquininha se for entrega).")

            if st.button("✅ Finalizar Pedido", type="primary", use_container_width=True):
                if not st.session_state.carrinho:
                    st.warning("Adicione pelo menos um item ao carrinho.")
                else:
                    try:
                        # Cadastra ou reaproveita cliente/endereço se informados
                        if tipo_pedido in ["Delivery", "Retirada"] and nome_cli and tel_busca:
                            cli_existente = executar_consulta(
                                "SELECT id_cliente FROM cliente WHERE telefone = %s",
                                (tel_busca.strip(),)
                            )
                            if cli_existente:
                                id_cliente_sel = cli_existente[0]["id_cliente"]
                            else:
                                id_cliente_sel = executar_insert_retornando_id(
                                    "INSERT INTO cliente (nome, telefone) VALUES (%s, %s)",
                                    (nome_cli.strip(), tel_busca.strip())
                                )

                            if tipo_pedido == "Delivery" and rua and bairro:
                                end_existente = executar_consulta(
                                    """SELECT id_endereco FROM endereco 
                                       WHERE id_cliente = %s AND rua = %s AND numero = %s AND bairro = %s 
                                       LIMIT 1""",
                                    (id_cliente_sel, rua.strip(), numero.strip(), bairro.strip())
                                )
                                if end_existente:
                                    id_endereco_sel = end_existente[0]["id_endereco"]
                                else:
                                    id_endereco_sel = executar_insert_retornando_id(
                                        """INSERT INTO endereco (id_cliente, rua, numero, bairro, ponto_referencia, principal) 
                                           VALUES (%s, %s, %s, %s, %s, 1)""",
                                        (id_cliente_sel, rua.strip(), numero.strip(), bairro.strip(), referencia.strip())
                                    )
                        id_atendente_ped = user["id"] if user["perfil"] == "Atendente" else None

                        # 1. Insere o Pedido (agora com observacao)
                        obs_limpa = observacao_pedido.strip() if observacao_pedido.strip() else None
                        id_pedido_novo = executar_insert_retornando_id(
                            """INSERT INTO pedido (id_cliente, id_endereco, id_atendente, origem, tipo, status, taxa_entrega, valor_total, observacao)
                               VALUES (%s, %s, %s, %s, %s, 'Em Preparo', %s, %s, %s)""",
                            (id_cliente_sel, id_endereco_sel, id_atendente_ped, origem_pedido, tipo_pedido, taxa_entrega, valor_total, obs_limpa)
                        )

                        # 2. Insere os Itens do Pedido
                        for item in st.session_state.carrinho:
                            executar_comando(
                                """INSERT INTO item_pedido (id_pedido, id_produto, quantidade, preco_unitario_momento)
                                   VALUES (%s, %s, %s, %s)""",
                                (id_pedido_novo, item["id_produto"], item["quantidade"], item["preco_unitario"])
                            )

                        # 3. Insere o Pagamento vinculado ao Caixa
                        executar_comando(
                            """INSERT INTO pagamento (id_pedido, id_caixa, forma, status, valor, troco_para)
                               VALUES (%s, %s, %s, %s, %s, %s)""",
                            (id_pedido_novo, caixa_ativo, forma_pag, status_pag, valor_total, troco_para if troco_para > 0 else None)
                        )

                        st.session_state.carrinho = []
                        for campo_cli in ["pdv_tel", "pdv_nome", "pdv_rua", "pdv_num", "pdv_bairro", "pdv_ref"]:
                            st.session_state[campo_cli] = ""
                        st.success(f"🎉 Pedido #{id_pedido_novo} registrado com sucesso e enviado para preparo!")
                    except Exception as err:
                        st.error(f"Erro ao gravar pedido: {err}")


# --------------------------------------------------------------------------
# MÓDULO 5: RELATÓRIOS E FILTROS GERENCIAIS (EXCLUSIVO TI)
# --------------------------------------------------------------------------
    elif menu == "Relatórios Gerenciais (TI)":
        st.header("📊 Relatórios Gerenciais e Análise de Vendas (TI)")

        # --- BARRA DE FILTROS ---
        with st.container(border=True):
            st.subheader("🔍 Filtros da Operação")
            f_col1, f_col2, f_col3 = st.columns([1.2, 1, 1])

            with f_col1:
                periodo_opcao = st.selectbox(
                    "Período",
                    ["Hoje (Dia)", "Últimos 7 dias (Semana)", "Mês Atual", "Todo o Período", "Personalizado"]
                )
                hoje = date.today()
                if periodo_opcao == "Hoje (Dia)":
                    dt_inicio, dt_fim = hoje, hoje
                elif periodo_opcao == "Últimos 7 dias (Semana)":
                    dt_inicio, dt_fim = hoje - timedelta(days=6), hoje
                elif periodo_opcao == "Mês Atual":
                    dt_inicio, dt_fim = hoje.replace(day=1), hoje
                elif periodo_opcao == "Todo o Período":
                    dt_inicio, dt_fim = date(2020, 1, 1), hoje + timedelta(days=1)
                else:
                    c_d1, c_d2 = st.columns(2)
                    dt_inicio = c_d1.date_input("De:", value=hoje - timedelta(days=7))
                    dt_fim = c_d2.date_input("Até:", value=hoje)

            with f_col2:
                cats_db = executar_consulta("SELECT id_categoria, nome FROM categoria ORDER BY nome")
                opcoes_cat = {c["nome"]: c["id_categoria"] for c in cats_db} if cats_db else {}
                cats_selecionadas = st.multiselect(
                    "Filtrar por Categoria(s)",
                    options=list(opcoes_cat.keys()),
                    placeholder="Todas as categorias"
                )

                tipos_selecionados = st.multiselect(
                    "Tipo de Atendimento",
                    options=["Balcão", "Retirada", "Delivery"],
                    placeholder="Todos os tipos"
                )

            with f_col3:
                # Carrega produtos (se houver categoria selecionada, filtra a lista de produtos automaticamente)
                if cats_selecionadas:
                    ids_cat_str = ",".join(str(opcoes_cat[c]) for c in cats_selecionadas)
                    prods_db = executar_consulta(
                        f"SELECT id_produto, nome FROM produto WHERE id_categoria IN ({ids_cat_str}) ORDER BY nome"
                    )
                else:
                    prods_db = executar_consulta("SELECT id_produto, nome FROM produto ORDER BY nome")

                opcoes_prod = {p["nome"]: p["id_produto"] for p in prods_db} if prods_db else {}
                prods_selecionados = st.multiselect(
                    "Filtrar por Produto(s) Específico(s)",
                    options=list(opcoes_prod.keys()),
                    placeholder="Todos os produtos"
                )

                formas_selecionadas = st.multiselect(
                    "Forma de Pagamento",
                    options=["PIX (Maquininha)", "Dinheiro", "Cartão de Crédito", "Cartão de Débito"],
                    placeholder="Todas as formas"
                )

        # --- MONTAGEM DINÂMICA DA CONSULTA SQL ---
        condicoes = ["DATE(p.data_hora) BETWEEN %s AND %s", "p.status != 'Cancelado'"]
        params = [dt_inicio, dt_fim]

        if cats_selecionadas:
            placeholders = ",".join(["%s"] * len(cats_selecionadas))
            condicoes.append(f"c.id_categoria IN ({placeholders})")
            params.extend([opcoes_cat[c] for c in cats_selecionadas])

        if prods_selecionados:
            placeholders = ",".join(["%s"] * len(prods_selecionados))
            condicoes.append(f"pr.id_produto IN ({placeholders})")
            params.extend([opcoes_prod[pr_nome] for pr_nome in prods_selecionados])

        if tipos_selecionados:
            placeholders = ",".join(["%s"] * len(tipos_selecionados))
            condicoes.append(f"p.tipo IN ({placeholders})")
            params.extend(tipos_selecionados)

        if formas_selecionadas:
            placeholders = ",".join(["%s"] * len(formas_selecionadas))
            condicoes.append(f"pg.forma IN ({placeholders})")
            params.extend(formas_selecionadas)

        where_sql = " AND ".join(condicoes)

        sql_relatorio = f"""
            SELECT 
                p.id_pedido,
                p.data_hora,
                p.tipo AS atendimento,
                p.origem,
                p.status AS status_pedido,
                c.nome AS categoria,
                pr.nome AS produto,
                ip.quantidade,
                ip.preco_unitario_momento AS preco_unitario,
                (ip.quantidade * ip.preco_unitario_momento) AS subtotal_item,
                COALESCE(pg.forma, 'Não informado') AS forma_pagamento,
                COALESCE(pg.status, 'Pendente') AS status_pagamento,
                COALESCE(at.nome, 'TI / Sistema') AS atendente
            FROM item_pedido ip
            JOIN pedido p ON ip.id_pedido = p.id_pedido
            JOIN produto pr ON ip.id_produto = pr.id_produto
            JOIN categoria c ON pr.id_categoria = c.id_categoria
            LEFT JOIN pagamento pg ON p.id_pedido = pg.id_pedido
            LEFT JOIN atendente at ON p.id_atendente = at.id_atendente
            WHERE {where_sql}
            ORDER BY p.data_hora DESC
        """

        dados_vendas = executar_consulta(sql_relatorio, tuple(params))

        if not dados_vendas:
            st.warning("Nenhuma venda encontrada para os filtros selecionados neste período.")
        else:
            df_vendas = pd.DataFrame(dados_vendas)
            df_vendas["subtotal_item"] = df_vendas["subtotal_item"].astype(float)
            df_vendas["preco_unitario"] = df_vendas["preco_unitario"].astype(float)
            df_vendas["quantidade"] = df_vendas["quantidade"].astype(int)

            # --- MÉTRICAS PRINCIPAIS (KPIs) ---
            faturamento_filtrado = df_vendas["subtotal_item"].sum()
            qtd_itens_vendidos = df_vendas["quantidade"].sum()
            qtd_pedidos_unicos = df_vendas["id_pedido"].nunique()
            ticket_medio = faturamento_filtrado / qtd_pedidos_unicos if qtd_pedidos_unicos > 0 else 0.0

            k1, k2, k3, k4 = st.columns(4)
            k1.metric("💰 Faturamento (Itens Filtrados)", f"R$ {faturamento_filtrado:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."))
            k2.metric("🧾 Pedidos Envolvidos", f"{qtd_pedidos_unicos}")
            k3.metric("🍗 Unidades Vendidas", f"{qtd_itens_vendidos}")
            k4.metric("📈 Ticket Médio (Filtro)", f"R$ {ticket_medio:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."))

            st.divider()

            # --- ABAS DE VISUALIZAÇÃO ANALÍTICA ---
            tab_prod, tab_cat, tab_pag, tab_detalhe = st.tabs([
                "🏆 Vendas por Produto",
                "📂 Vendas por Categoria",
                "💳 Por Forma de Pagamento",
                "📋 Extrato Completo (Pedidos)"
            ])

            with tab_prod:
                resumo_prod = (
                    df_vendas.groupby(["categoria", "produto"], as_index=False)
                    .agg(
                        qtd_vendida=("quantidade", "sum"),
                        pedidos_presente=("id_pedido", "nunique"),
                        faturamento_total=("subtotal_item", "sum")
                    )
                    .sort_values(by="faturamento_total", ascending=False)
                )
                st.dataframe(resumo_prod, use_container_width=True, hide_index=True)

            with tab_cat:
                resumo_cat = (
                    df_vendas.groupby("categoria", as_index=False)
                    .agg(
                        qtd_itens=("quantidade", "sum"),
                        faturamento_total=("subtotal_item", "sum")
                    )
                    .sort_values(by="faturamento_total", ascending=False)
                )
                col_c1, col_c2 = st.columns([1.2, 1])
                with col_c1:
                    st.dataframe(resumo_cat, use_container_width=True, hide_index=True)
                with col_c2:
                    st.bar_chart(resumo_cat.set_index("categoria")["faturamento_total"])

            with tab_pag:
                resumo_pag = (
                    df_vendas.groupby("forma_pagamento", as_index=False)
                    .agg(
                        itens_vendidos=("quantidade", "sum"),
                        total_recebido=("subtotal_item", "sum")
                    )
                    .sort_values(by="total_recebido", ascending=False)
                )
                st.dataframe(resumo_pag, use_container_width=True, hide_index=True)

            with tab_detalhe:
                st.dataframe(df_vendas, use_container_width=True, hide_index=True)
                csv_export = df_vendas.to_csv(index=False, sep=";").encode("utf-8-sig")
                st.download_button(
                    label="📥 Exportar Relatório Filtrado (Excel / CSV)",
                    data=csv_export,
                    file_name=f"relatorio_vendas_{dt_inicio}_a_{dt_fim}.csv",
                    mime="text/csv"
                )
# --------------------------------------------------------------------------
    # MÓDULO 3: COZINHA & EXPEDIÇÃO (ATENDENTE E TI)
    # --------------------------------------------------------------------------
    elif menu == "Cozinha & Entregas":
        st.header("🔥 Cozinha & Expedição de Entregas")

        if st.button("🔄 Atualizar Painel"):
            st.rerun()

        tab_cozinha, tab_expedicao, tab_historico_op, tab_cancelar = st.tabs([
            "👨‍🍳 Fila da Cozinha (Em Preparo)",
            "🛵 Expedição & Balcão (Prontos / Em Rota)",
            "✅ Concluídos Hoje",
            "❌ Cancelar Pedido"
        ])
        # --- ABA 1: FILA DA COZINHA (FILTRA POR vai_para_cozinha = 1) ---
        with tab_cozinha:
        # 1. RESUMO CONSOLIDADO: QUANTIDADE TOTAL POR PRODUTO EM PREPARO
            resumo_preparo = executar_consulta("""
                SELECT pr.nome AS produto, SUM(ip.quantidade) AS total_unidades, COUNT(DISTINCT p.id_pedido) AS qtd_pedidos
                FROM item_pedido ip
                JOIN pedido p ON ip.id_pedido = p.id_pedido
                JOIN produto pr ON ip.id_produto = pr.id_produto
                JOIN categoria cat ON pr.id_categoria = cat.id_categoria
                WHERE p.status = 'Em Preparo' AND cat.vai_para_cozinha = 1
                GROUP BY pr.id_produto, pr.nome
                ORDER BY total_unidades DESC, pr.nome ASC
            """)

            if resumo_preparo:
                st.subheader("📊 Resumo Total em Preparo (Produção)")
                total_geral_itens = sum(int(r["total_unidades"]) for r in resumo_preparo)
                st.caption(f"Total geral na fila da cozinha agora: **{total_geral_itens} unidade(s)**")

                # Exibe em cards horizontais (até 4 por linha) para leitura rápida na cozinha
                cols_res = st.columns(min(len(resumo_preparo), 4))
                for i, item_res in enumerate(resumo_preparo):
                    with cols_res[i % 4]:
                        st.metric(
                            label=item_res["produto"],
                            value=f"{int(item_res['total_unidades'])} un.",
                            delta=f"em {item_res['qtd_pedidos']} pedido(s)",
                            delta_color="off"
                        )
                st.divider()

            st.subheader("Pedidos Aguardando Preparo")
            st.subheader("Pedidos Aguardando Preparo")
            # Busca pedidos 'Em Preparo' que tenham pelo menos 1 item cuja categoria vai_para_cozinha = 1
            pedidos_cozinha = executar_consulta("""
                SELECT DISTINCT p.id_pedido, p.data_hora, p.tipo, p.origem, p.observacao,
                       COALESCE(c.nome, 'Cliente Balcão') AS cliente
                FROM pedido p
                JOIN item_pedido ip ON p.id_pedido = ip.id_pedido
                JOIN produto pr ON ip.id_produto = pr.id_produto
                JOIN categoria cat ON pr.id_categoria = cat.id_categoria
                LEFT JOIN cliente c ON p.id_cliente = c.id_cliente
                WHERE p.status = 'Em Preparo' AND cat.vai_para_cozinha = 1
                ORDER BY p.data_hora ASC
            """)

            # Verifica também pedidos 'Em Preparo' que NÃO têm nenhum item de cozinha (ex: só bebidas)
            pedidos_sem_cozinha = executar_consulta("""
                SELECT p.id_pedido, p.tipo, p.observacao, COALESCE(c.nome, 'Cliente Balcão') AS cliente
                FROM pedido p
                LEFT JOIN cliente c ON p.id_cliente = c.id_cliente
                WHERE p.status = 'Em Preparo'
                  AND p.id_pedido NOT IN (
                      SELECT DISTINCT ip2.id_pedido
                      FROM item_pedido ip2
                      JOIN produto pr2 ON ip2.id_produto = pr2.id_produto
                      JOIN categoria cat2 ON pr2.id_categoria = cat2.id_categoria
                      WHERE cat2.vai_para_cozinha = 1
                  )
            """)
            if pedidos_sem_cozinha:
                st.info(f"🥤 Há **{len(pedidos_sem_cozinha)} pedido(s)** apenas com itens prontos (bebidas/sobremesas) aguardando liberação direta.")
                for psc in pedidos_sem_cozinha:
                    c_sc1, c_sc2 = st.columns([3, 1])
                    c_sc1.write(f"**Pedido #{psc['id_pedido']}** ({psc['tipo']}) — {psc['cliente']}")
                    if c_sc2.button("Mover para Pronto", key=f"sc_pronto_{psc['id_pedido']}"):
                        executar_comando("UPDATE pedido SET status = 'Pronto' WHERE id_pedido = %s", (psc["id_pedido"],))
                        st.rerun()
                st.divider()

            if not pedidos_cozinha:
                st.success("🎉 Nenhum pedido pendente na fila da cozinha no momento!")
            else:
                cols_coz = st.columns(2)
                for idx, ped in enumerate(pedidos_cozinha):
                    with cols_coz[idx % 2]:
                        with st.container(border=True):
                            st.markdown(f"### 🧾 Pedido #{ped['id_pedido']} — `{ped['tipo']}`")
                            st.caption(f"Cliente: **{ped['cliente']}** | Origem: {ped['origem']} | Hora: {ped['data_hora']}")

                            # Lista apenas os itens desse pedido que vão para a cozinha
                            itens_coz = executar_consulta("""
                                SELECT pr.nome, ip.quantidade, pr.descricao
                                FROM item_pedido ip
                                JOIN produto pr ON ip.id_produto = pr.id_produto
                                JOIN categoria cat ON pr.id_categoria = cat.id_categoria
                                WHERE ip.id_pedido = %s AND cat.vai_para_cozinha = 1
                            """, (ped["id_pedido"],))

                            for it in itens_coz:
                                st.markdown(f"- **{it['quantidade']}x {it['nome']}**")
                                if it.get("descricao"):
                                    st.caption(f"  _{it['descricao']}_")
                                if ped.get("observacao"):
                                    st.warning(f"📝 **Observação:** {ped['observacao']}")

                            if st.button("✅ Marcar Pedido como PRONTO", key=f"btn_pronto_{ped['id_pedido']}", type="primary", use_container_width=True):
                                executar_comando("UPDATE pedido SET status = 'Pronto' WHERE id_pedido = %s", (ped["id_pedido"],))
                                st.toast(f"Pedido #{ped['id_pedido']} marcado como Pronto!")
                                st.rerun()

        # --- ABA 2: EXPEDIÇÃO E BALCÃO ---
        with tab_expedicao:
            col_prontos, col_em_rota = st.columns(2)

            with col_prontos:
                st.subheader("📦 Prontos para Retirada / Envio")
                pedidos_prontos = executar_consulta("""
                    SELECT p.id_pedido, p.tipo, p.valor_total, p.taxa_entrega, p.observacao,
                           COALESCE(c.nome, 'Balcão') AS cliente, c.telefone,
                           e.rua, e.numero, e.bairro, e.ponto_referencia,
                           pg.forma, pg.status AS status_pag, pg.troco_para
                    FROM pedido p
                    LEFT JOIN cliente c ON p.id_cliente = c.id_cliente
                    LEFT JOIN endereco e ON p.id_endereco = e.id_endereco
                    LEFT JOIN pagamento pg ON p.id_pedido = pg.id_pedido
                    WHERE p.status = 'Pronto'
                    ORDER BY p.data_hora ASC
                """)

                entregadores_ativos = executar_consulta("SELECT id_entregador, nome FROM entregador WHERE ativo = TRUE ORDER BY nome")
                mapa_entregadores = {ent["nome"]: ent["id_entregador"] for ent in entregadores_ativos} if entregadores_ativos else {}

                if not pedidos_prontos:
                    st.info("Nenhum pedido aguardando retirada ou despacho.")
                else:
                    for pp in pedidos_prontos:
                        with st.container(border=True):
                            st.markdown(f"**Pedido #{pp['id_pedido']} — `{pp['tipo']}`** ({pp['cliente']})")
                            st.markdown(f"Total: **R$ {float(pp['valor_total']):.2f}** | Pagamento: `{pp['forma']}` (**{pp['status_pag']}**)")

                            # Mostra todos os itens do pedido (incluindo bebidas para conferência na sacola)
                            todos_itens = executar_consulta("""
                                SELECT pr.nome, ip.quantidade
                                FROM item_pedido ip
                                JOIN produto pr ON ip.id_produto = pr.id_produto
                                WHERE ip.id_pedido = %s
                            """, (pp["id_pedido"],))
                            resumo_sacola = ", ".join([f"{i['quantidade']}x {i['nome']}" for i in todos_itens])
                            st.caption(f"Sacola completa: {resumo_sacola}")

                            if pp["tipo"] in ["Balcão", "Retirada"]:
                                if st.button("🤝 Entregar ao Cliente (Finalizar)", key=f"fin_balcao_{pp['id_pedido']}", type="primary", use_container_width=True):
                                    executar_comando("UPDATE pedido SET status = 'Entregue' WHERE id_pedido = %s", (pp["id_pedido"],))
                                    executar_comando("UPDATE pagamento SET status = 'Pago' WHERE id_pedido = %s", (pp["id_pedido"],))
                                    st.rerun()
                            else:
                                # Delivery: precisa vincular entregador
                                end_txt = f"{pp['rua']}, {pp['numero']} - {pp['bairro']}" if pp.get("rua") else "Endereço não informado"
                                st.write(f"📍 **Endereço:** {end_txt}")
                                if pp["status_pag"] != "Pago":
                                    if pp["forma"] == "PIX (Maquininha)" or "Cartão" in str(pp["forma"]):
                                        st.warning("📲 **Atenção:** Enviar maquininha com o entregador!")
                                    elif pp["forma"] == "Dinheiro" and pp.get("troco_para"):
                                        troco = float(pp["troco_para"]) - float(pp["valor_total"])
                                        st.warning(f"💵 **Atenção:** Enviar troco de R$ {max(0.0, troco):.2f} (troco para R$ {float(pp['troco_para']):.2f})")

                                if not mapa_entregadores:
                                    st.error("Cadastre um entregador ativo em Cadastros (Gestão) para despachar.")
                                else:
                                    ent_sel = st.selectbox("Escolher Entregador", list(mapa_entregadores.keys()), key=f"sel_ent_{pp['id_pedido']}")
                                    if st.button("🛵 Despachar para Entrega", key=f"desp_{pp['id_pedido']}", type="primary", use_container_width=True):
                                        executar_comando(
                                            "UPDATE pedido SET status = 'Saiu para Entrega', id_entregador = %s WHERE id_pedido = %s",
                                            (mapa_entregadores[ent_sel], pp["id_pedido"])
                                        )
                                        st.rerun()

            with col_em_rota:
                st.subheader("🛵 Em Rota de Entrega")
                em_rota = executar_consulta("""
                    SELECT p.id_pedido, p.valor_total, COALESCE(c.nome, 'Cliente') AS cliente,
                           e.bairro, ent.nome AS entregador, pg.forma, pg.status AS status_pag
                    FROM pedido p
                    LEFT JOIN cliente c ON p.id_cliente = c.id_cliente
                    LEFT JOIN endereco e ON p.id_endereco = e.id_endereco
                    LEFT JOIN entregador ent ON p.id_entregador = ent.id_entregador
                    LEFT JOIN pagamento pg ON p.id_pedido = pg.id_pedido
                    WHERE p.status = 'Saiu para Entrega'
                    ORDER BY p.data_hora ASC
                """)
                if not em_rota:
                    st.info("Nenhum entregador na rua no momento.")
                else:
                    for er in em_rota:
                        with st.container(border=True):
                            st.markdown(f"**Pedido #{er['id_pedido']}** — Bairro: **{er['bairro'] or 'N/I'}**")
                            st.write(f"Motoboy: **{er['entregador']}** | Cliente: {er['cliente']}")
                            st.caption(f"Valor: R$ {float(er['valor_total']):.2f} ({er['forma']} - {er['status_pag']})")
                            if st.button("✅ Confirmar Entrega (Baixa Manual)", key=f"baixa_ti_{er['id_pedido']}"):
                                executar_comando("UPDATE pedido SET status = 'Entregue' WHERE id_pedido = %s", (er["id_pedido"],))
                                executar_comando("UPDATE pagamento SET status = 'Pago' WHERE id_pedido = %s", (er["id_pedido"],))
                                st.rerun()

        # --- ABA 3: CONCLUÍDOS HOJE ---
        with tab_historico_op:
            concluidos = executar_consulta("""
                SELECT p.id_pedido, p.data_hora, p.tipo, COALESCE(c.nome, 'Balcão') AS cliente,
                       COALESCE(ent.nome, '-') AS entregador, p.valor_total, pg.forma
                FROM pedido p
                LEFT JOIN cliente c ON p.id_cliente = c.id_cliente
                LEFT JOIN entregador ent ON p.id_entregador = ent.id_entregador
                LEFT JOIN pagamento pg ON p.id_pedido = pg.id_pedido
                WHERE p.status = 'Entregue' AND DATE(p.data_hora) = CURDATE()
                ORDER BY p.id_pedido DESC
            """)
            if concluidos:
                st.dataframe(pd.DataFrame(concluidos), use_container_width=True, hide_index=True)
            else:
                st.caption("Nenhum pedido finalizado hoje ainda.")

# --- ABA 4: CANCELAMENTO DE PEDIDOS (ATENDENTE E TI) ---
        with tab_cancelar:
            st.subheader("❌ Cancelar Pedido em Andamento")
            st.caption("Ao cancelar um pedido, ele sai da fila da cozinha/entrega e tem seu pagamento estornado do caixa.")

            pedidos_ativos = executar_consulta("""
                SELECT p.id_pedido, p.data_hora, p.tipo, p.status, p.valor_total, p.observacao,
                       COALESCE(c.nome, 'Cliente Balcão') AS cliente,
                       COALESCE(pg.forma, 'N/I') AS forma_pag,
                       COALESCE(pg.status, 'Pendente') AS status_pag
                FROM pedido p
                LEFT JOIN cliente c ON p.id_cliente = c.id_cliente
                LEFT JOIN pagamento pg ON p.id_pedido = pg.id_pedido
                WHERE p.status IN ('Em Preparo', 'Pronto', 'Saiu para Entrega')
                ORDER BY p.id_pedido DESC
            """)

            if not pedidos_ativos:
                st.info("Não há pedidos ativos em andamento para cancelar no momento.")
            else:
                mapa_cancel = {
                    f"Pedido #{pa['id_pedido']} — {pa['cliente']} ({pa['tipo']} | Status: {pa['status']} | R$ {float(pa['valor_total']):.2f})": pa
                    for pa in pedidos_ativos
                }
                ped_cancel_label = st.selectbox("Selecione o Pedido para Cancelar", list(mapa_cancel.keys()))
                ped_c = mapa_cancel[ped_cancel_label]

                # Mostra os itens do pedido selecionado para conferência antes de cancelar
                itens_c = executar_consulta("""
                    SELECT pr.nome, ip.quantidade, ip.preco_unitario_momento
                    FROM item_pedido ip
                    JOIN produto pr ON ip.id_produto = pr.id_produto
                    WHERE ip.id_pedido = %s
                """, (ped_c["id_pedido"],))

                with st.container(border=True):
                    st.markdown(f"**Resumo do Pedido #{ped_c['id_pedido']}**")
                    st.write(f"- **Cliente:** {ped_c['cliente']} | **Tipo:** {ped_c['tipo']}")
                    st.write(f"- **Status Atual:** `{ped_c['status']}` | **Pagamento:** {ped_c['forma_pag']} (`{ped_c['status_pag']}`)")
                    if itens_c:
                        lista_it_txt = ", ".join([f"{i['quantidade']}x {i['nome']}" for i in itens_c])
                        st.write(f"- **Itens:** {lista_it_txt}")

                    with st.form(key=f"form_cancelar_{ped_c['id_pedido']}"):
                        motivo_cancel = st.text_input(
                            "Motivo do Cancelamento (Obrigatório)",
                            placeholder="Ex: Cliente desistiu, pedido duplicado, endereço fora da área..."
                        )
                        confirmar_cancel = st.form_submit_button("🚫 Confirmar Cancelamento do Pedido", type="primary")

                    if confirmar_cancel:
                        if not motivo_cancel.strip():
                            st.warning("Informe o motivo do cancelamento antes de confirmar.")
                        else:
                            obs_anterior = f"{ped_c['observacao']} | " if ped_c.get("observacao") else ""
                            nova_obs = f"{obs_anterior}[CANCELADO por {user['nome']}: {motivo_cancel.strip()}]"

                            # 1. Atualiza o status do pedido e registra o motivo/autor na observação
                            executar_comando(
                                "UPDATE pedido SET status = 'Cancelado', observacao = %s WHERE id_pedido = %s",
                                (nova_obs[:255], ped_c["id_pedido"])
                            )

                            # 2. Cancela o pagamento vinculado para estornar do saldo esperado do caixa
                            executar_comando(
                                "UPDATE pagamento SET status = 'Cancelado' WHERE id_pedido = %s",
                                (ped_c["id_pedido"],)
                            )

                            st.session_state["msg_cancelamento_ok"] = f"Pedido #{ped_c['id_pedido']} cancelado com sucesso e valor estornado do caixa!"
                            st.rerun()

            # Exibe a mensagem de confirmação persistente após o rerun
            if "msg_cancelamento_ok" in st.session_state:
                st.success(st.session_state.pop("msg_cancelamento_ok"))

    # --------------------------------------------------------------------------
    # MÓDULO 3B: MINHAS ENTREGAS (EXCLUSIVO ENTREGADOR)
    # --------------------------------------------------------------------------
    elif menu == "Minhas Entregas":
        st.header(f"🛵 Minhas Entregas — {user['nome']}")

        if st.button("🔄 Atualizar Lista"):
            st.rerun()

        minhas_entregas = executar_consulta("""
            SELECT p.id_pedido, p.valor_total, COALESCE(c.nome, 'Cliente') AS cliente, c.telefone,
                   e.rua, e.numero, e.bairro, e.complemento, e.ponto_referencia,
                   pg.forma, pg.status AS status_pag, pg.troco_para
            FROM pedido p
            LEFT JOIN cliente c ON p.id_cliente = c.id_cliente
            LEFT JOIN endereco e ON p.id_endereco = e.id_endereco
            LEFT JOIN pagamento pg ON p.id_pedido = pg.id_pedido
            WHERE p.id_entregador = %s AND p.status = 'Saiu para Entrega'
            ORDER BY p.data_hora ASC
        """, (user["id"],))

        if not minhas_entregas:
            st.success("Você não possui entregas pendentes em rota no momento.")
        else:
            for me in minhas_entregas:
                with st.container(border=True):
                    st.subheader(f"📦 Pedido #{me['id_pedido']} — {me['cliente']}")
                    st.write(f"📞 **Telefone:** {me['telefone'] or 'Não informado'}")
                    st.write(f"📍 **Endereço:** {me['rua']}, {me['numero']} — **{me['bairro']}**")
                    if me.get("complemento") or me.get("ponto_referencia"):
                        st.caption(f"Complemento/Ref: {me.get('complemento') or ''} {me.get('ponto_referencia') or ''}")

                    st.divider()
                    st.markdown(f"### Valor do Pedido: **R$ {float(me['valor_total']):.2f}**")
                    if me["status_pag"] == "Pago":
                        st.success("✅ **JÁ ESTÁ PAGO!** Apenas entregar ao cliente.")
                    else:
                        st.error(f"💰 **COBRAR NA ENTREGA:** {me['forma']}")
                        if me["forma"] == "PIX (Maquininha)" or "Cartão" in str(me["forma"]):
                            st.info("📲 Passar na **Maquininha** na hora da entrega.")
                        elif me["forma"] == "Dinheiro" and me.get("troco_para"):
                            troco = float(me["troco_para"]) - float(me["valor_total"])
                            st.info(f"💵 Cliente pagará com R$ {float(me['troco_para']):.2f} (Troco: R$ {max(0.0, troco):.2f})")

                    if st.button("✅ Confirmar Entrega Realizada", key=f"ent_ok_{me['id_pedido']}", type="primary", use_container_width=True):
                        executar_comando("UPDATE pedido SET status = 'Entregue' WHERE id_pedido = %s", (me["id_pedido"],))
                        # Se o entregador estiver com caixa aberto, vincula o recebimento pendente ao caixa dele; caso contrário mantém o caixa do pedido
                        cx_ent = executar_consulta(
                            "SELECT id_caixa FROM caixa WHERE id_entregador = %s AND status = 'Aberto'",
                            (user["id"],)
                        )
                        if cx_ent and me["status_pag"] != "Pago":
                            executar_comando(
                                "UPDATE pagamento SET status = 'Pago', id_caixa = %s WHERE id_pedido = %s",
                                (cx_ent[0]["id_caixa"], me["id_pedido"])
                            )
                        else:
                            executar_comando("UPDATE pagamento SET status = 'Pago' WHERE id_pedido = %s", (me["id_pedido"],))

                        st.success(f"Pedido #{me['id_pedido']} entregue e baixado com sucesso!")
                        st.rerun()