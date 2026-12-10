from django.urls import path, reverse_lazy
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_not_required

from .views import (
    dashboard,
    home,
    login_view,
    login_destaque,
    logout_view,
    ficha_op,
    salvar_conferencia,
    salvar_observacao,
    salvar_apontamento_view,
    qualidade_home,
    estoque_home,
    ficha_logistica,
    qualidade_inspecao,
    pedidos,
    relatorio_mrp_view,
    exportar_mrp_excel,
    salvar_inspecao,
    teste_socket,
    password_reset_view,
    criar_acesso_cliente,
    indicadores_view,
    analise_comercial,
    analise_producao,
    posicao_estoque_view,
    exportar_posicao_estoque_excel,
    relatorios_diversos,
    previsao_demanda,
    exportar_previsao_demanda_excel,
    controle_peso,
    qualidade_controle,
    chao_fabrica,
    atualizar_ordem_chao_fabrica,
    relatorio_lote_validade,
    exportar_lote_validade_excel,
    relatorio_classificacao_cliente,
    exportar_classificacao_cliente_excel,
    agenda_reunioes,
    agenda_conectar,
    sincronizar_agenda,
    sincronizar_todas_agendas_view,
    indicadores_comercial_dados,
    indicadores_financeiro_dados,
    financeiro_dre,
    exportar_financeiro_dre,
    monitor_carga_view,
    pedidos_view,
    relatorio_aprovacao_mp_qualidade,
    exportar_aprovacao_mp_qualidade,
    visualizar_aprovacao_mp_qualidade,
    receber_login_destaque,
    agente_comercial_view,
    agente_comercial_chat,
    relatorio_estrutura,
    exportar_estrutura_produto_excel,
    criar_reuniao,
    responder_convite,
    editar_reuniao,
    analisar_pedidos_producao,
    autorizar_op,
    autorizar_rc,
    etiquetas_view,
    buscar_fornecedores_view
    
)


urlpatterns = [

    # ========================================================
    # 🔓 ROTAS PÚBLICAS
    # ========================================================



    path(
        "login/",
        login_not_required(login_view),
        name="login",
    ),
    
    path(
    "login-destaque/",
    login_not_required(login_destaque),
    name="login_destaque",
    ),

    path(
        "esqueci-senha/",
        login_not_required(password_reset_view),
        name="password_reset",
    ),

    path(
        "esqueci-senha/enviado/",
        login_not_required(
            auth_views.PasswordResetDoneView.as_view(
                template_name="password_reset_done.html"
            )
        ),
        name="password_reset_done",
    ),


    # ========================================================
    # 🔒 ROTAS PROTEGIDAS
    #
    # O LoginRequiredMiddleware protege automaticamente
    # todas estas rotas.
    # ========================================================

    path(
        "",
        dashboard,
        name="dashboard",
    ),

    path(
        "op/",
        home,
        name="home",
    ),

    path(
        "logout/",
        logout_view,
        name="logout",
    ),

    path(
        "ficha/<int:codigo_op>/",
        ficha_op,
        name="ficha_op",
    ),

    path(
        "salvar-conferencia/",
        salvar_conferencia,
        name="salvar_conferencia",
    ),

    path(
        "salvar-observacao/",
        salvar_observacao,
        name="salvar_observacao",
    ),

    path(
        "salvar-apontamento/",
        salvar_apontamento_view,
        name="salvar_apontamento",
    ),

    path(
        "qualidade/",
        qualidade_home,
        name="qualidade_home",
    ),

    path(
        "qualidade/inspecao/<int:cod_prod>/",
        qualidade_inspecao,
        name="qualidade_inspecao",
    ),

    path(
        "estoque/",
        estoque_home,
        name="estoque_home",
    ),

    path(
        "logistica/<int:codigo_op>/",
        ficha_logistica,
        name="ficha_logistica",
    ),

    path(
        "pedidos/",
        pedidos,
        name="pedidos",
    ),

    path(
        "relatorios/mrp/",
        relatorio_mrp_view,
        name="relatorio_mrp",
    ),

    path(
        "relatorios/mrp/exportar/",
        exportar_mrp_excel,
        name="exportar_mrp_excel",
    ),

    path(
        "qualidade/salvar/",
        salvar_inspecao,
        name="salvar_inspecao",
    ),

    path(
        "teste-socket/",
        teste_socket,
        name="teste_socket",
    ),

    path(
        "portal/clientes/",
        criar_acesso_cliente,
        name="criar_acesso_cliente",
    ),

    path(
        "alterar-senha/",
        auth_views.PasswordChangeView.as_view(
            template_name="alterar_senha.html",
            success_url=reverse_lazy("dashboard"),
        ),
        name="password_change",
    ),


    # ========================================================
    # INDICADORES
    # ========================================================

    path(
        "indicadores/",
        indicadores_view,
        name="indicadores",
    ),

    path(
        "analise-comercial/",
        analise_comercial,
        name="analise_comercial",
    ),

    path(
        "analise-producao/",
        analise_producao,
        name="analise_producao",
    ),


    # ========================================================
    # RELATÓRIOS
    # ========================================================

    path(
        "relatorios/",
        relatorios_diversos,
        name="relatorios_diversos",
    ),

    path(
        "relatorios/posicao-estoque/",
        posicao_estoque_view,
        name="posicao_estoque",
    ),

    path(
        "relatorios/posicao-estoque/excel/",
        exportar_posicao_estoque_excel,
        name="exportar_posicao_estoque_excel",
    ),

    path(
        "relatorios/previsao-demanda/",
        previsao_demanda,
        name="previsao_demanda",
    ),

    path(
        "relatorios/previsao-demanda/exportar/",
        exportar_previsao_demanda_excel,
        name="exportar_previsao_demanda_excel",
    ),

    path(
        "relatorios/chao-fabrica/",
        chao_fabrica,
        name="chao_fabrica",
    ),

    path(
        "relatorios/chao-fabrica/atualizar-ordem/",
        atualizar_ordem_chao_fabrica,
        name="atualizar_ordem_chao_fabrica",
    ),


    # ========================================================
    # QUALIDADE
    # ========================================================

    path(
        "qualidade/controle/",
        qualidade_controle,
        name="qualidade_controle",
    ),

    path(
        "qualidade/controle-peso/",
        controle_peso,
        name="controle_peso",
    ),


    # ========================================================
    # LOTE / VALIDADE
    # ========================================================

    path(
        "relatorio/lote-validade/",
        relatorio_lote_validade,
        name="relatorio_lote_validade",
    ),

    path(
        "relatorio/lote-validade/exportar/",
        exportar_lote_validade_excel,
        name="exportar_lote_validade_excel",
    ),


    # ========================================================
    # CLASSIFICAÇÃO DE CLIENTES
    # ========================================================

    path(
        "relatorios/classificacao-cliente/",
        relatorio_classificacao_cliente,
        name="relatorio_classificacao_cliente",
    ),

    path(
        "relatorios/classificacao-cliente/exportar/",
        exportar_classificacao_cliente_excel,
        name="exportar_classificacao_cliente_excel",
    ),


    # ========================================================
    # AGENDA
    # ========================================================

    path(
        "agenda/reunioes/",
        agenda_reunioes,
        name="agenda_reunioes",
    ),

    path(
        "agenda/conectar/",
        agenda_conectar,
        name="agenda_conectar",
    ),

    path(
        "agenda/sincronizar/",
        sincronizar_agenda,
        name="sincronizar_agenda",
    ),

    path(
        "agenda/sincronizar-todas/",
        sincronizar_todas_agendas_view,
        name="sincronizar_todas_agendas",
    ),

    path(
    "agenda/criar-reuniao/",
    criar_reuniao,
    name="criar_reuniao"
    ),
    
    
    path(
    "agenda/responder/<uuid:token>/<str:resposta>/",
    login_not_required(responder_convite),
        name="responder_convite",
    ),
    
    
    path(
    "agenda/reuniao/<int:reuniao_id>/editar/",
    editar_reuniao,
    name="editar_reuniao",
    ),


    # ========================================================
    # DADOS DOS INDICADORES
    # ========================================================

    path(
        "indicadores/comercial/dados/",
        indicadores_comercial_dados,
        name="indicadores_comercial_dados",
    ),

    path(
        "indicadores/financeiro/dados/",
        indicadores_financeiro_dados,
        name="indicadores_financeiro_dados",
    ),


    # ========================================================
    # FINANCEIRO
    # ========================================================

    path(
        "relatorios/financeiro/dre/",
        financeiro_dre,
        name="financeiro_dre",
    ),
    
    path(
    "relatorios/financeiro-dre/exportar/",
        exportar_financeiro_dre,
    name="exportar_financeiro_dre"
),
    
        path(
        "relatorios/monitor-carga/",
        monitor_carga_view,
        name="monitor_carga"
    ),
        
        path(
    "indicadores/comercial/pedidos/",
        pedidos_view,
    name="comercial_pedidos"
),
        
        
        path(
    "relatorios/aprovacao-mp-qualidade/",
    relatorio_aprovacao_mp_qualidade,
    name="relatorio_aprovacao_mp_qualidade"
),
        
    path(
    "relatorios/aprovacao-mp-qualidade/exportar/",
    exportar_aprovacao_mp_qualidade,
    name="exportar_aprovacao_mp_qualidade"
),
    path(
    "relatorios/aprovacao-mp-qualidade/visualizar/<int:id_inspecao>/",
    visualizar_aprovacao_mp_qualidade,
    name="visualizar_aprovacao_mp_qualidade"
),
    path(
    "receber-login-destaque/",
    login_not_required(receber_login_destaque),
    name="receber_login_destaque",
),
    
    path(
    "agente-comercial/",
    agente_comercial_view,
    name="agente_comercial"
),
    
    path(
    "agente-comercial/chat/",
    agente_comercial_chat,
    name="agente_comercial_chat"),
    
    path(
        "relatorios/estrutura-produto/",
        relatorio_estrutura,
        name="relatorio_estrutura"
    ),
    
    path(
    "relatorios/estrutura-produto/exportar/",
    exportar_estrutura_produto_excel,
    name="exportar_estrutura_produto_excel"
),
    
    path(
    "producao/analisar/",
    analisar_pedidos_producao,
    name="analisar_pedidos_producao"
),
    
    path(
    "producao/autorizar-op/",
    autorizar_op,
    name="autorizar_op"
),

path(
    "producao/autorizar-rc/",
    autorizar_rc,
    name="autorizar_rc"
),

    path(
        "etiquetas/",
        etiquetas_view,
        name="etiquetas"
    ),
    
    path(
    "buscar-fornecedores/",
    buscar_fornecedores_view,
    name="buscar_fornecedores"
),
]
