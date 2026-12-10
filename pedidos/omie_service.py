from multiprocessing.util import info

import requests
from django.conf import settings
from django.core.cache import cache
from sqlalchemy.engine import url
from .mysql_service import consultar_status_qualidade
import pandas as pd 

import hashlib
import math







def listar_ops(atualizar=False):

    if not atualizar:
        ops = cache.get("lista_ops")

        if ops:
            print("🟢 CACHE OPS")
            return ops

    try:
        print("🔴 OMIE OPS")

        todas_ops = []
        pagina = 1

        while True:

            payload = {
                "call": "ListarOrdemProducao",
                "app_key": settings.OMIE_APP_KEY,
                "app_secret": settings.OMIE_APP_SECRET,
                "param": [{
                    "pagina": pagina,
                    "registros_por_pagina": 50
                }]
            }

            response = requests.post(
                "https://app.omie.com.br/api/v1/produtos/op/",
                json=payload,
                timeout=30
            )

            response.raise_for_status()
            retorno = response.json()

            if retorno.get("faultstring") or retorno.get("faultcode"):
                return {"erro": retorno}

            registros = retorno.get("cadastros", [])

            todas_ops.extend(registros)

            total_paginas = int(retorno.get("total_de_paginas", pagina))

            if pagina >= total_paginas:
                break

            pagina += 1

        resultado = {
            "cadastros": todas_ops,
            "total_de_registros": len(todas_ops)
        }

        cache.set("lista_ops", resultado, timeout=1800)

        return resultado

    except Exception as e:
        return {"erro": str(e)}


        
        
        
def consultar_produto(codigo_produto):

    cache_key = f'produto_{codigo_produto}'

    produto = cache.get(cache_key)

    if produto:

        print(f'CACHE PRODUTO {codigo_produto}')

        return produto

    payload = {
        "call": "ConsultarProduto",
        "app_key": settings.OMIE_APP_KEY,
        "app_secret": settings.OMIE_APP_SECRET,
        "param": [
            {
                "codigo_produto": codigo_produto,
                "codigo_produto_integracao": "",
                "codigo": ""
            }
        ]
    }

    print(f'OMIE PRODUTO {codigo_produto}')

    response = requests.post(
        "https://app.omie.com.br/api/v1/geral/produtos/",
        json=payload,
        timeout=30
    )

    produto = response.json()

    cache.set(
        cache_key,
        produto,
        timeout=86400
    )

    return produto



def consultar_op(codigo_op):

    cache_key = f'op_{codigo_op}'

    op = cache.get(cache_key)

    if op:

        print(f'🟢 CACHE OP {codigo_op}')

        return op

    print(f'🔴 OMIE OP {codigo_op}')

    payload = {
        "call": "ConsultarOrdemProducao",
        "app_key": settings.OMIE_APP_KEY,
        "app_secret": settings.OMIE_APP_SECRET,
        "param": [
            {
                "cCodIntOP": "",
                "nCodOP": codigo_op
            }
        ]
    }

    response = requests.post(
        "https://app.omie.com.br/api/v1/produtos/op/",
        json=payload,
        timeout=30
    )

    op = response.json()

    cache.set(
        cache_key,
        op,
        timeout=1800
    )

    return op


def listar_locais_estoque():

    payload = {
        "call": "ListarLocaisEstoque",
        "app_key": settings.OMIE_APP_KEY,
        "app_secret": settings.OMIE_APP_SECRET,
        "param": [
            {
                "nPagina": 1,
                "nRegPorPagina": 50
            }
        ]
    }

    response = requests.post(
        "https://app.omie.com.br/api/v1/estoque/local/",
        json=payload,
        timeout=30
    )

    return response.json()


def consultar_pedido(numero_pedido):

    payload = {
        "call": "ConsultarPedido",
        "app_key": settings.OMIE_APP_KEY,
        "app_secret": settings.OMIE_APP_SECRET,
        "param": [
            {
                "numero_pedido": numero_pedido
            }
        ]
    }

    response = requests.post(
        "https://app.omie.com.br/api/v1/produtos/pedido/",
        json=payload
    )

    return response.json()


import re

def extrair_numero_pedido(texto):

    match = re.search(
        r'pedido de venda nº (\d+)',
        texto
    )

    if match:
        return int(match.group(1))

    return None


def listar_lotes():

    url = "https://app.omie.com.br/api/v1/produtos/produtoslote/"

    payload = {
        "call": "ListarLotes",
        "app_key": settings.OMIE_APP_KEY,
        "app_secret": settings.OMIE_APP_SECRET,
        "param": [
            {
                "nPagina": 1,
                "nRegPorPagina": 500
            }
        ]
    }

    response = requests.post(
        url,
        json=payload
    )

    return response.json()

    
    
def consultar_estoque_local(cod_local):

    pagina = 1

    resultados = []

    while True:

        payload = {

            "call": "ListarPosEstoque",

            "app_key": settings.OMIE_APP_KEY,

            "app_secret": settings.OMIE_APP_SECRET,

            "param": [
                {
                    "nPagina": pagina,
                    "nRegPorPagina": 50,
                    "cExibeTodos": "S",
                    "codigo_local_estoque": cod_local
                }
            ]
        }

        response = requests.post(
            settings.OMIE_API_URL_ESTOQUE,
            json=payload,
            timeout=30
        )

        data = response.json()

        produtos = data.get(
            'produtos',
            []
        )

        if not produtos:
            break

        resultados.extend(produtos)

        total_paginas = data.get(
            'nTotPaginas',
            1
        )

        if pagina >= total_paginas:
            break

        pagina += 1

    return resultados


def listar_quarentena():

    produtos = cache.get(
        'estoque_quarentena'
    )

    if produtos:

        print('🟢 CACHE QUARENTENA')

        return produtos

    print('🔴 OMIE QUARENTENA')

    produtos = consultar_estoque_local(
        1770134348
    )

    cache.set(
        'estoque_quarentena',
        produtos,
        300
    )

    return produtos


def listar_movimentos_entrada():
    
    payload = {
    "call": "ListarMovimentos",
    "app_key": settings.OMIE_APP_KEY,
    "app_secret": settings.OMIE_APP_SECRET,
    "param": [
        {
            "pagina": 1,
            "registros_por_pagina": 500,
            "codigo_local_estoque": 1770134348
        }
    ]
}
    
    
def listar_movimentos_entrada(data_inicial, data_final):

    payload = {
        "call": "ListarMovimentos",
        "app_key": settings.OMIE_APP_KEY,
        "app_secret": settings.OMIE_APP_SECRET,
        "param": [
            {
                "pagina": 1,
                "registros_por_pagina": 500,
                "data_inicial": data_inicial,
                "data_final": data_final,
                "hora_inicial": "00:00:00",
                "hora_final": "23:59:59",
                "codigo_local_estoque": 1770134348
            }
        ]
    }

    response = requests.post(
        "https://app.omie.com.br/api/v1/estoque/movestoque/",
        json=payload
    )

    data = response.json()

    entradas = []

    for produto in data.get("cadastros", []):

        for movimento in produto.get("movimentos", []):

            if movimento.get("nQtdeEntradas", 0) > 0:

                entradas.append({

                    "codigo": produto["cCodigo"],

                    "descricao": produto["cDescricao"],

                    "data": movimento["dDataMovimento"],

                    "quantidade": movimento["nQtdeEntradas"],

                    "cod_prod": produto["nCodProd"]

                })

    return entradas


def listar_pedidos_compra(data_inicial, data_final):

    payload = {
        "call": "PesquisarPedCompra",
        "app_key": settings.OMIE_APP_KEY,
        "app_secret": settings.OMIE_APP_SECRET,
        "param": [{
            "nPagina": 1,
            "nRegsPorPagina": 50,

            "lApenasImportadoApi": "T",
            "lExibirPedidosPendentes": "T",
            "lExibirPedidosFaturados": "T",
            "lExibirPedidosRecebidos": "T",
            "lExibirPedidosCancelados": "T",
            "lExibirPedidosEncerrados": "T",
            "lExibirPedidosRecParciais": "T",
            "lExibirPedidosFatParciais": "T",

            "dDataInicial": data_inicial,
            "dDataFinal": data_final,

            "lApenasAlterados": "T",
        }]
    }

    response = requests.post(
        "https://app.omie.com.br/api/v1/produtos/pedidocompra/",
        json=payload
    )

    return response.json()

def criar_indice_pedidos(data):

    indice = {}

    for pedido in data.get("pedidos_pesquisa", []):

        cab = pedido["cabecalho_consulta"]

        for item in pedido.get("produtos_consulta", []):

            indice[item["nCodProd"]] = {

                "pedido": cab["cNumero"],
                "cod_pedido": cab["nCodPed"],
                "cod_fornecedor": cab["nCodFor"],
                "data_pedido": cab["dIncData"],
                "quantidade": item["nQtde"]
            }
    #print("===== INDICE =====")
    #pprint(indice)

    return indice


def consultar_fornecedor(cod_fornecedor):

    payload = {
        "call": "ConsultarCliente",
        "app_key": settings.OMIE_APP_KEY,
        "app_secret": settings.OMIE_APP_SECRET,
        "param": [{
            "codigo_cliente_omie": cod_fornecedor,
            "codigo_cliente_integracao": ""
        }]
    }

    response = requests.post(
        "https://app.omie.com.br/api/v1/geral/clientes/",
        json=payload
    )

    return response.json()

def criar_indice_lotes(data):

    indice = {}

    for produto in data.get("listaLotes", []):

        cod_prod = produto["ident"]["nCodProd"]
        lotes = produto.get("lotes", [])

        indice[cod_prod] = []

        for lote in lotes:

            indice[cod_prod].append({
                "lote": lote["cNumLote"],
                "fabricacao": lote["dDataFabricacao"],
                "validade": lote["dDataValidade"],

                # Quantidade que entrou originalmente no lote
                "quantidade_entrada": lote["nQuantEntrada"],

                # Saldo atual
                "quantidade": lote["nQuantDisponivel"],
            })

    return indice


def listar_entradas_com_fornecedor(data_inicial, data_final):

    entradas = listar_movimentos_entrada(
        data_inicial,
        data_final
    )

    pedidos = listar_pedidos_compra(
        data_inicial,
        data_final
    )

    lotes = listar_lotes()

    indice = criar_indice_pedidos(pedidos)
    indice_lotes = criar_indice_lotes(lotes)

    cache_fornecedor = {}

    novas_entradas = []

    # ==========================================================
    # Criar saldo de associação dos lotes
    # ==========================================================

    saldo_lotes = {}

    for cod_prod, lotes_produto in indice_lotes.items():

        saldo_lotes[cod_prod] = []

        for lote in lotes_produto:

            saldo_lotes[cod_prod].append({
                **lote,
                "saldo_associacao": float(
                    lote.get("quantidade_entrada", 0)
                )
            })

    # ==========================================================
    # Entradas
    # ==========================================================

    for entrada in entradas:

        # ======================================================
        # Pedido + Fornecedor
        # ======================================================

        info = indice.get(entrada["cod_prod"])

        if info:

            cod_for = info["cod_fornecedor"]

            if cod_for == 0:

                entrada["fornecedor"] = "Não cadastrado"

            else:

                if cod_for not in cache_fornecedor:

                    fornecedor = consultar_fornecedor(cod_for)

                    cache_fornecedor[cod_for] = (
                        fornecedor["razao_social"]
                    )

                entrada["fornecedor"] = (
                    cache_fornecedor[cod_for]
                )

            entrada.update(info)

        # ======================================================
        # Lotes do produto
        # ======================================================

        lotes_produto = saldo_lotes.get(
            entrada["cod_prod"],
            []
        )

        if not lotes_produto:

            entrada["lote"] = "Não cadastrado"
            entrada["fabricacao"] = "Não cadastrado"
            entrada["validade"] = "Não cadastrado"
            entrada["status"] = "PENDENTE"

            novas_entradas.append(entrada)

            continue

        # ======================================================
        # Quantidade da entrada
        # ======================================================

        quantidade_restante = float(
            entrada["quantidade"]
        )

        # ======================================================
        # Associar entrada aos lotes
        # ======================================================

        for lote in lotes_produto:

            saldo_lote = lote["saldo_associacao"]

            if saldo_lote <= 0:
                continue

            if quantidade_restante <= 0:
                break

            quantidade_associada = min(
                quantidade_restante,
                saldo_lote
            )

            nova_entrada = entrada.copy()

            nova_entrada["lote"] = lote["lote"]
            nova_entrada["fabricacao"] = lote["fabricacao"]
            nova_entrada["validade"] = lote["validade"]

            nova_entrada["quantidade"] = quantidade_associada

            # Nova entrada começa pendente
            nova_entrada["status"] = "PENDENTE"

            novas_entradas.append(nova_entrada)

            # ==================================================
            # Baixa o lote já utilizado
            # ==================================================

            lote["saldo_associacao"] -= quantidade_associada

            quantidade_restante -= quantidade_associada

    return novas_entradas


def buscar_cliente_cnpj(cnpj):

    pagina = 1

    while True:

        payload = {
            "call": "ListarClientes",
            "app_key": settings.OMIE_APP_KEY,
            "app_secret": settings.OMIE_APP_SECRET,
            "param": [{
                "pagina": pagina,
                "registros_por_pagina": 50,
                "apenas_importado_api": "N"
            }]
        }

        response = requests.post(
            "https://app.omie.com.br/api/v1/geral/clientes/",
            json=payload
        )

        dados = response.json()

        clientes = dados.get("clientes_cadastro", [])

        for cliente in clientes:

            if cliente.get("cnpj_cpf", "").replace(".", "").replace("/", "").replace("-", "") == \
               cnpj.replace(".", "").replace("/", "").replace("-", ""):

                return cliente

        if pagina >= dados.get("total_de_paginas", 1):
            break

        pagina += 1

    return None




import requests
from django.conf import settings

# Cache em memória por processo
_CACHE_ESTRUTURAS = {}


def consultar_estrutura(id_produto):
    id_produto = int(id_produto)

    print("======== CONSULTAR ESTRUTURA ========")
    print("ID PRODUTO:", id_produto)

    # Reutiliza estrutura já consultada
    if id_produto in _CACHE_ESTRUTURAS:
        print(f"CACHE ESTRUTURA -> {id_produto}")
        return _CACHE_ESTRUTURAS[id_produto]

    payload = {
        "call": "ConsultarEstrutura",
        "app_key": settings.OMIE_APP_KEY,
        "app_secret": settings.OMIE_APP_SECRET,
        "param": [
            {
                "idProduto": id_produto,
                "intProduto": "",
                "codProduto": ""
            }
        ]
    }

    try:
        response = requests.post(
            "https://app.omie.com.br/api/v1/geral/malha/",
            json=payload,
            timeout=(5, 30)
        )

        print(
            f"OMIE ESTRUTURA -> Produto: {id_produto} "
            f"| HTTP: {response.status_code}",
            flush=True
        )

        if response.status_code != 200:
            print(
                f"ERRO OMIE ESTRUTURA -> "
                f"Produto: {id_produto} | "
                f"Resposta: {response.text[:2000]}",
                flush=True
            )
            response.raise_for_status()

        dados = response.json()

        # Só armazena no cache após resposta válida
        _CACHE_ESTRUTURAS[id_produto] = dados

        return dados

    except requests.RequestException as erro:
        print(
            f"FALHA NA API OMIE -> Produto: {id_produto} "
            f"| Erro: {erro}",
            flush=True
        )
        raise

    except ValueError as erro:
        print(
            f"RESPOSTA JSON INVÁLIDA -> Produto: {id_produto} "
            f"| Erro: {erro}",
            flush=True
        )
        raise





def listar_pedidos_etapa_20():

    payload = {
        "call": "ListarPedidos",
        "app_key": settings.OMIE_APP_KEY,
        "app_secret": settings.OMIE_APP_SECRET,
        "param": [{
            "pagina": 1,
            "registros_por_pagina": 50,
            "apenas_importado_api": "N"
        }]
    }

    response = requests.post(
        "https://app.omie.com.br/api/v1/produtos/pedido/",
        json=payload,
        timeout=60
    )

    response.raise_for_status()

    dados = response.json()

    if dados.get("faultstring"):
        raise Exception(dados["faultstring"])

    pedidos = []

    # Cache para não consultar o mesmo cliente várias vezes
    cache_clientes = {}

    for pedido in dados.get("pedido_venda_produto", []):

        cabecalho = pedido.get("cabecalho", {})

        if str(cabecalho.get("etapa")) != "20":
            continue

        codigo_cliente = cabecalho.get("codigo_cliente")

        # Consulta o cadastro do cliente apenas uma vez
        if codigo_cliente not in cache_clientes:

            dados_cliente = consultar_fornecedor(codigo_cliente)

            cache_clientes[codigo_cliente] = (
                dados_cliente.get("razao_social")
                or dados_cliente.get("nome_fantasia")
                or "Cliente não identificado"
            )

        nome_cliente = cache_clientes[codigo_cliente]

        for item in pedido.get("det", []):

            produto = item.get("produto", {})

            pedidos.append({
                "codigo_pedido": cabecalho.get("codigo_pedido"),
                "numero_pedido": cabecalho.get("numero_pedido"),
                "codigo_cliente": codigo_cliente,
                "nome_cliente": nome_cliente,
                "etapa": cabecalho.get("etapa"),
                "codigo_produto": produto.get("codigo_produto"),
                "descricao": produto.get("descricao"),
                "quantidade": produto.get("quantidade"),
                "valor_unitario": produto.get("valor_unitario"),
                "valor_total": produto.get("valor_total"),
                "codigo_item": produto.get("codigo_item")
            })

    return pd.DataFrame(pedidos)




def consultar_estruturas_pedidos(df_pedidos):

    if df_pedidos is None or df_pedidos.empty:
        return pd.DataFrame()

    estruturas_cache = {}
    linhas = []

    for _, pedido in df_pedidos.iterrows():

        id_produto = pedido["codigo_produto"]

        base = {
            "codigo_pedido": pedido["codigo_pedido"],
            "numero_pedido": pedido["numero_pedido"],
            "codigo_cliente": pedido["codigo_cliente"],
            "nome_cliente": pedido.get("nome_cliente"),
            "etapa": pedido["etapa"],
            "codigo_produto": id_produto,
            "descricao_produto": pedido["descricao"],
            "quantidade_pedido": pedido["quantidade"],
        }

        try:
            if id_produto not in estruturas_cache:
                estruturas_cache[id_produto] = consultar_estrutura(
                    id_produto
                )

            estrutura = estruturas_cache[id_produto] or {}

            ident = estrutura.get("ident", {})
            itens = estrutura.get("itens", [])

            # Produto sem estrutura
            if not itens:
                linhas.append({
                    **base,
                    "status": "SEM_ESTRUTURA",
                    "mensagem": "Produto sem estrutura cadastrada."
                })
                continue

            # Produto com estrutura
            for item in itens:

                linhas.append({
                    **base,

                    "id_produto_acabado": ident.get("idProduto"),
                    "idProdMalha": item.get("idProdMalha"),
                    "codProdMalha": item.get("codProdMalha"),
                    "descrProdMalha": item.get("descrProdMalha"),
                    "quantProdMalha": item.get("quantProdMalha"),
                    "tipoProdMalha": item.get("tipoProdMalha"),
                    "unidProdMalha": item.get("unidProdMalha"),
                    "percPerdaProdMalha": item.get("percPerdaProdMalha"),

                    "item_completo": item,
                    "status": "ESTRUTURA_ENCONTRADA",
                    "mensagem": "Estrutura consultada com sucesso."
                })

        except Exception as e:

            linhas.append({
                **base,
                "status": "ERRO_CONSULTA",
                "mensagem": str(e)
            })

    return pd.DataFrame(linhas)



def calcular_necessidade_componentes(df_estruturas):

    if df_estruturas is None or df_estruturas.empty:
        return pd.DataFrame()

    df = df_estruturas.copy()

    df["quantProdMalha"] = pd.to_numeric(
        df["quantProdMalha"], errors="coerce"
    ).fillna(0)

    df["quantidade_pedido"] = pd.to_numeric(
        df["quantidade_pedido"], errors="coerce"
    ).fillna(0)

    df["percPerdaProdMalha"] = pd.to_numeric(
        df["percPerdaProdMalha"], errors="coerce"
    ).fillna(0)

    df["necessidade"] = (
        df["quantProdMalha"] * df["quantidade_pedido"]
    )

    df["necessidade"] *= (
        1 + df["percPerdaProdMalha"] / 100
    )

    return df



# ============================================================
# CONSULTAR LOCAIS DE ESTOQUE
# ============================================================

_DESCRICOES_LOCAIS = {}


def listar_locais_estoque():

    payload = {
        "call": "ListarLocaisEstoque",
        "app_key": settings.OMIE_APP_KEY,
        "app_secret": settings.OMIE_APP_SECRET,
        "param": [{
            "nPagina": 1,
            "nRegPorPagina": 100
        }]
    }

    response = requests.post(
        "https://app.omie.com.br/api/v1/estoque/local/",
        json=payload,
        timeout=30
    )

    response.raise_for_status()

    data = response.json()

    if "faultstring" in data:
        raise Exception(data["faultstring"])

    locais = data.get("locaisEncontrados", [])

    for local in locais:
        codigo = local.get("codigo_local_estoque")
        descricao = local.get("descricao") or "Descrição não informada"

        if codigo is not None:
            _DESCRICOES_LOCAIS[str(codigo)] = descricao

    return locais


# ============================================================
# MAPEAR ESTOQUES DE TERCEIROS
# ============================================================

def montar_mapa_estoques_terceiros():

    locais = listar_locais_estoque()

    mapa = {}

    for local in locais:

        if str(local.get("tipo")) != "3":
            continue

        codigo_cliente = local.get("codigo_cliente")
        codigo_local = local.get("codigo_local_estoque")

        if not codigo_cliente or not codigo_local:
            continue

        codigo_cliente = int(codigo_cliente)
        codigo_local = int(codigo_local)

        mapa[codigo_cliente] = codigo_local

        descricao = local.get("descricao") or "Descrição não informada"

        _DESCRICOES_LOCAIS[str(codigo_local)] = descricao

    return mapa


# ============================================================
# CONSULTAR POSIÇÃO DO ESTOQUE
# ============================================================

def consultar_estoque(id_produto, local_estoque=0):

    payload = {
        "call": "PosicaoEstoque",
        "app_key": settings.OMIE_APP_KEY,
        "app_secret": settings.OMIE_APP_SECRET,
        "param": [{
            "codigo_local_estoque": int(local_estoque),
            "id_prod": int(id_produto),
            "cod_int": ""
        }]
    }

    response = requests.post(
        "https://app.omie.com.br/api/v1/estoque/consulta/",
        json=payload,
        timeout=30
    )

    response.raise_for_status()

    data = response.json()

    if "faultstring" in data:
        raise Exception(data["faultstring"])

    return data


# ============================================================
# CONSULTAR ESTOQUE DA ESTRUTURA
# ============================================================

def consultar_estoque_estrutura(
    df_necessidade,
    estoque_cache=None,
    saldo_virtual=None,
    mapa_estoques=None
):

    if df_necessidade is None or df_necessidade.empty:
        return pd.DataFrame()

    if estoque_cache is None:
        estoque_cache = {}

    if saldo_virtual is None:
        saldo_virtual = {}

    if mapa_estoques is None:
        mapa_estoques = montar_mapa_estoques_terceiros()

    ESTOQUES_INTERNOS = {
        "01": 1756664183,
        "02": 1756664265
    }

    resultado = []

    for _, row in df_necessidade.iterrows():

        codigo_cliente = row.get("codigo_cliente")

        if pd.isna(codigo_cliente):
            continue

        codigo_cliente = int(codigo_cliente)
        id_produto = int(row["idProdMalha"])

        # Prioridade: estoque de terceiros do cliente
        local_estoque = mapa_estoques.get(codigo_cliente)

        if local_estoque:
            origem_estoque = "TERCEIROS"

        else:
            tipo_componente = str(
                row.get("tipoProdMalha", "")
            ).strip()

            local_estoque = ESTOQUES_INTERNOS.get(tipo_componente)

            if not local_estoque:
                continue

            origem_estoque = "INTERNO"

        chave = (id_produto, int(local_estoque))

        # Consulta ou reutiliza o saldo da Omie
        if chave not in estoque_cache:

            estoque_cache[chave] = consultar_estoque(
                id_produto,
                local_estoque
            )

        estoque = estoque_cache[chave]

        if chave not in saldo_virtual:

            saldo_virtual[chave] = float(
                estoque.get("saldo", 0) or 0
            )

        necessidade = float(row["necessidade"] or 0)
        saldo_disponivel = saldo_virtual[chave]

        comprar = max(
            0,
            necessidade - max(0, saldo_disponivel)
        )

        status = (
            "OK"
            if saldo_disponivel >= necessidade
            else "COMPRAR"
        )

        # Evita utilizar o mesmo saldo em mais de um item
        saldo_virtual[chave] -= necessidade

        resultado.append({
            **row.to_dict(),
            "local_estoque": local_estoque,
            "origem_estoque": origem_estoque,
            "saldo": saldo_disponivel,
            "fisico": estoque.get("fisico", 0),
            "reservado": estoque.get("reservado", 0),
            "pendente": estoque.get("pendente", 0),
            "estoque_minimo": estoque.get("estoque_minimo", 0),
            "comprar": comprar,
            "status": status
        })

    return pd.DataFrame(resultado)


def processar_pedidos_etapa_20():

    # 1. Buscar pedidos da etapa 20
    df_pedidos = listar_pedidos_etapa_20()

    if df_pedidos is None or df_pedidos.empty:
        return pd.DataFrame()

    # 2. Consultar estruturas de todos os produtos
    df_estruturas = consultar_estruturas_pedidos(df_pedidos)

    if df_estruturas.empty:
        return pd.DataFrame()

    # 3. Separar produtos com estrutura
    df_com_estrutura = df_estruturas[
        df_estruturas["status"] == "ESTRUTURA_ENCONTRADA"
    ].copy()

    # Manter produtos sem estrutura ou com erro
    df_sem_estrutura = df_estruturas[
        df_estruturas["status"] != "ESTRUTURA_ENCONTRADA"
    ].copy()

    # 4. Se nenhum produto tiver estrutura, retorna os feedbacks
    if df_com_estrutura.empty:
        return df_sem_estrutura

    # 5. Calcular necessidade dos componentes
    df_necessidade = calcular_necessidade_componentes(
        df_com_estrutura
    )

    # 6. Preparar controles de estoque
    estoque_cache = {}
    saldo_virtual = {}

    try:
        mapa_estoques = montar_mapa_estoques_terceiros()

        # 7. Consultar estoque dos componentes
        df_estoque = consultar_estoque_estrutura(
            df_necessidade,
            estoque_cache=estoque_cache,
            saldo_virtual=saldo_virtual,
            mapa_estoques=mapa_estoques
        )

    except Exception as e:

        # Preservar os produtos mesmo se a consulta de estoque falhar
        df_estoque = df_necessidade.copy()
        df_estoque["status"] = "ERRO_CONSULTA_ESTOQUE"
        df_estoque["mensagem"] = str(e)

    # 8. Juntar todos os resultados
    resultado = pd.concat(
        [df_estoque, df_sem_estrutura],
        ignore_index=True,
        sort=False
    )

    return resultado



def criar_ordem_producao(
    df_produto,
    tipo_operacao="ENVASE_MANUAL",
    peso_limite_batida=350
):
    if df_produto is None or df_produto.empty:
        return {"sucesso": False, "erro": "Nenhum produto informado."}

    pedido = df_produto.iloc[0]

    numero_pedido = str(pedido["numero_pedido"])
    codigo_pedido = int(pedido["codigo_pedido"])
    codigo_produto = int(pedido["codigo_produto"])
    quantidade = float(pedido["quantidade_pedido"])

    if quantidade <= 0:
        return {"sucesso": False, "erro": "Quantidade inválida."}

    # Calcula o peso somente dos componentes em KG
    filtro_kg = (
        df_produto["unidProdMalha"]
        .fillna("")
        .astype(str)
        .str.strip()
        .str.upper()
        .eq("KG")
    )

    peso_total = pd.to_numeric(
        df_produto.loc[filtro_kg, "necessidade"],
        errors="coerce"
    ).fillna(0).sum()

    # Define a quantidade de OPs
    if tipo_operacao == "ENVASE_MANUAL":
        numero_ops = 1

    elif tipo_operacao == "BATIDA_INTERNA":
        limite = float(peso_limite_batida or 0)

        if limite <= 0:
            return {
                "sucesso": False,
                "erro": "Limite de KG inválido."
            }

        if peso_total <= 0:
            return {
                "sucesso": False,
                "erro": "Não foi possível calcular o peso da batida."
            }

        numero_ops = max(1, math.ceil(peso_total / limite))

    else:
        return {
            "sucesso": False,
            "erro": "Tipo de operação inválido."
        }

    url = getattr(
        settings,
        "OMIE_API_URL_OP",
        "https://app.omie.com.br/api/v1/produtos/op/"
    )

    resultados = []

    # Distribui a quantidade entre as OPs
    quantidade_base = quantidade / numero_ops
    quantidade_distribuida = 0

    for i in range(numero_ops):

        if i == numero_ops - 1:
            quantidade_op = round(
                quantidade - quantidade_distribuida, 6
            )
        else:
            quantidade_op = round(quantidade_base, 6)
            quantidade_distribuida += quantidade_op

        identificador = hashlib.sha1(
            f"{codigo_pedido}:{codigo_produto}:{i + 1}".encode()
        ).hexdigest()[:16]

        cod_int_op = f"OP{identificador}"

        payload = {
            "call": "IncluirOrdemProducao",
            "app_key": settings.OMIE_APP_KEY,
            "app_secret": settings.OMIE_APP_SECRET,
            "param": [{
                "identificacao": {
                    "cCodIntOP": cod_int_op,
                    "dDtPrevisao": pd.Timestamp.now().strftime("%d/%m/%Y"),
                    "nCodProduto": codigo_produto,
                    "nQtde": quantidade_op
                },
                "observacoes": {
                    "cObs": (
                        f"OP {i + 1}/{numero_ops} gerada mediante "
                        f"autorização do portal. Pedido {numero_pedido}"
                    )
                }
            }]
        }

        try:
            response = requests.post(
                url,
                json=payload,
                headers={"Content-Type": "application/json"},
                timeout=60
            )

            resposta = response.json()

            if response.status_code != 200 or resposta.get("faultstring") or resposta.get("faultcode"):
                return {
                    "sucesso": False,
                    "erro": resposta,
                    "ops_criadas": resultados,
                    "numero_ops": numero_ops
                }

            resultados.append({
                "cod_int_op": cod_int_op,
                "resposta": resposta
            })

        except Exception as e:
            return {
                "sucesso": False,
                "erro": str(e),
                "ops_criadas": resultados,
                "numero_ops": numero_ops
            }

    return {
        "sucesso": True,
        "codigo_pedido": codigo_pedido,
        "numero_pedido": numero_pedido,
        "codigo_produto": codigo_produto,
        "numero_ops": numero_ops,
        "ops_criadas": resultados
    }
    
    


def criar_requisicao_compra(df_produto, componentes_selecionados=None):

    if df_produto is None or df_produto.empty:
        return {"sucesso": False, "erro": "Nenhum produto informado."}

    df_compras = df_produto.copy()

    df_compras["comprar"] = pd.to_numeric(
        df_compras["comprar"], errors="coerce"
    ).fillna(0)

    # Mantém somente componentes com necessidade de compra
    df_compras = df_compras[df_compras["comprar"] > 0].copy()

    # Se o usuário selecionou componentes específicos, filtra aqui
    if componentes_selecionados is not None:

        if not componentes_selecionados:
            return {
                "sucesso": False,
                "erro": "Nenhum componente foi selecionado."
            }

        df_compras = df_compras[
            df_compras["idProdMalha"].astype(str).isin(
                [str(x) for x in componentes_selecionados]
            )
        ].copy()

    if df_compras.empty:
        return {
            "sucesso": False,
            "erro": "Não existem componentes autorizados para compra."
        }

    pedido = df_compras.iloc[0]

    codigo_pedido = int(pedido["codigo_pedido"])
    numero_pedido = str(pedido["numero_pedido"])
    codigo_produto = int(pedido["codigo_produto"])

    # Agrupa somente os componentes autorizados
    df_compras = (
        df_compras
        .groupby(["idProdMalha"], as_index=False)
        .agg({"comprar": "sum"})
    )

    identificador = hashlib.sha1(
        f"{codigo_pedido}:{codigo_produto}:RC".encode()
    ).hexdigest()[:16]

    cod_int_req = f"RC{identificador}"

    itens = []

    for _, row in df_compras.iterrows():

        itens.append({
            "codIntItem": "",
            "codIntProd": "",
            "codItem": 0,
            "codProd": int(row["idProdMalha"]),
            "obsItem": f"Pedido {numero_pedido}",
            "precoUnit": 0,
            "qtde": float(row["comprar"])
        })

    url = getattr(
        settings,
        "OMIE_API_URL_REQUISICAO",
        "https://app.omie.com.br/api/v1/produtos/requisicaocompra/"
    )

    payload = {
        "call": "IncluirReq",
        "app_key": settings.OMIE_APP_KEY,
        "app_secret": settings.OMIE_APP_SECRET,
        "param": [{
            "codCateg": "2.04.06",
            "codIntReqCompra": cod_int_req,
            "codProj": 0,
            "codReqCompra": 0,
            "dtSugestao": pd.Timestamp.now().strftime("%d/%m/%Y"),
            "obsIntReqCompra": f"Pedido {numero_pedido}",
            "obsReqCompra": (
                f"Requisição gerada mediante autorização do portal. "
                f"Pedido {numero_pedido} - Produto {codigo_produto}"
            ),
            "ItensReqCompra": itens
        }]
    }

    try:
        response = requests.post(
            url,
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=60
        )

        resposta = response.json()

        if (
            response.status_code != 200
            or resposta.get("faultstring")
            or resposta.get("faultcode")
        ):
            return {
                "sucesso": False,
                "erro": resposta
            }

        return {
            "sucesso": True,
            "codigo_pedido": codigo_pedido,
            "numero_pedido": numero_pedido,
            "codigo_produto": codigo_produto,
            "cod_int_req": cod_int_req,
            "resposta": resposta
        }

    except Exception as e:
        return {
            "sucesso": False,
            "erro": str(e)
        }




def verificar_op_aberta(codigo_produto, codigo_pedido):

    resultado = listar_ops()

    if resultado.get("erro"):
        return {
            "erro": True,
            "mensagem": resultado["erro"]
        }

    ops = resultado.get("cadastros", [])

    prefixo = f"Pedido {codigo_pedido}"

    for op in ops:

        identificacao = op.get("identificacao", {})
        observacoes = op.get("observacoes", {})
        outras_inf = op.get("outrasInf", {})

        produto_op = str(identificacao.get("nCodProduto", ""))
        concluida = str(
            outras_inf.get("cConcluida", "")
        ).upper()

        observacao = observacoes.get("cObs", "")

        if (
            produto_op == str(codigo_produto)
            and prefixo in observacao
            and concluida == "N"
        ):
            return {
                "existe": True,
                "numero_op": identificacao.get("cNumOP"),
                "codigo_op": identificacao.get("nCodOP"),
                "etapa": op.get("infAdicionais", {}).get("cEtapa")
            }

    return {"existe": False}





def extrair_produto_omie(codigo_produto, colunas_desejadas=None):

    payload = {
        "call": "ConsultarProduto",
        "app_key": settings.OMIE_APP_KEY,
        "app_secret": settings.OMIE_APP_SECRET,
        "param": [{"codigo": codigo_produto}]
    }
    
    OMIE_API_URL_PROD="https://app.omie.com.br/api/v1/geral/produtos/"
    
    headers = {
    "Content-Type": "application/json"
    }

    response = requests.post(OMIE_API_URL_PROD, headers=headers, json=payload)

    if response.status_code != 200:
        raise Exception(response.text)

    data = response.json()

    if "faultstring" in data:
        raise Exception(data["faultstring"])

    df = pd.json_normalize([data])

    df = df.astype(object).where(pd.notnull(df), None)
    df.columns = [c.replace(".", "_") for c in df.columns]

    if colunas_desejadas:
        colunas_existentes = [
            c for c in colunas_desejadas if c in df.columns
        ]
        df = df[colunas_existentes]

    return df.to_dict(orient="records")



def consultar_lote(nCodProd, nIdLocal=0, colunas_desejadas=None):

    payload = {
        "call": "ConsultarLote",
        "app_key": settings.OMIE_APP_KEY,
        "app_secret": settings.OMIE_APP_SECRET,
        "param": [{
            "nCodProd": int(nCodProd),
            "cCodIntProd": "",
            "nIdLocal": int(nIdLocal)
        }]
    }
    
    OMIE_API_URL_LOTE="https://app.omie.com.br/api/v1/produtos/produtoslote/"
    
    headers = {
    "Content-Type": "application/json"
    }

    response = requests.post(OMIE_API_URL_LOTE, headers=headers, json=payload)

    if response.status_code != 200:
        raise Exception(response.text)

    data = response.json()

    if "faultstring" in data:
        raise Exception(data["faultstring"])

    registros = []

    ident = data.get("ident", {})

    for lote in data.get("lotes", []):
        registros.append({**ident, **lote})

    df = pd.DataFrame(registros)

    if df.empty:
        return []

    df.columns = [c.replace(".", "_") for c in df.columns]

    for coluna in ["dDataFabricacao", "dDataValidade"]:
        if coluna in df.columns:
            df[coluna] = (
                pd.to_datetime(
                    df[coluna],
                    format="%d/%m/%Y",
                    errors="coerce"
                ).dt.strftime("%Y-%m-%d")
            )

    if colunas_desejadas:
        df = df[
            [c for c in colunas_desejadas if c in df.columns]
        ]

    return df.to_dict(orient="records")




def buscar_fornecedores(termo):

    pagina = 1
    fornecedores_encontrados = []

    termo = termo.strip().lower()

    if len(termo) < 3:
        return []

    while True:

        payload = {
            "call": "ListarClientes",
            "app_key": settings.OMIE_APP_KEY,
            "app_secret": settings.OMIE_APP_SECRET,
            "param": [{
                "pagina": pagina,
                "registros_por_pagina": 50,
                "apenas_importado_api": "N"
            }]
        }

        response = requests.post(
            "https://app.omie.com.br/api/v1/geral/clientes/",
            json=payload
        )

        response.raise_for_status()

        dados = response.json()

        if "faultstring" in dados:
            raise Exception(dados["faultstring"])

        clientes = dados.get("clientes_cadastro", [])

        for cliente in clientes:

            nome = cliente.get("razao_social", "")

            if termo in nome.lower():

                fornecedores_encontrados.append({
                    "codigo": cliente.get("codigo_cliente_omie"),
                    "nome": nome,
                    "cnpj": cliente.get("cnpj_cpf")
                })

        if pagina >= dados.get("total_de_paginas", 1):
            break

        pagina += 1

    return fornecedores_encontrados
