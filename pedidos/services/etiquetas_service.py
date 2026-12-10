import pandas as pd

from ..omie_service import extrair_produto_omie, consultar_lote


def buscar_etiquetas(codigo_produto):

    colunas_produto = [
        "codigo_produto",
        "descricao",
        "codigo",
        "descricao_familia"
    ]

    # 1. Consultar produto no OMIE
    dados_produto = extrair_produto_omie(
        codigo_produto=codigo_produto,
        colunas_desejadas=colunas_produto
    )

    if not dados_produto:
        return []

    df_produto = pd.DataFrame(dados_produto)

    nCodProd = df_produto.loc[0, "codigo_produto"]

    # 2. Consultar lotes do produto
    dados_lotes = consultar_lote(
        nCodProd=nCodProd,
        nIdLocal=0
    )

    if not dados_lotes:
        return []

    df_lotes = pd.DataFrame(dados_lotes)

    # 3. Cruzar produto com lotes
    df_final = df_produto.merge(
        df_lotes[
            [
                "nCodProd",
                "cNumLote",
                "dDataValidade"
            ]
        ],
        left_on="codigo_produto",
        right_on="nCodProd",
        how="left"
    )

    # 4. Remover coluna auxiliar
    df_final.drop(columns=["nCodProd"], inplace=True)

    # 5. Eliminar duplicidades
    df_final.drop_duplicates(
        subset=[
            "codigo_produto",
            "descricao",
            "codigo",
            "descricao_familia",
            "cNumLote",
            "dDataValidade"
        ],
        inplace=True
    )

    # 6. Retornar lista de dicionários
    return df_final.to_dict(orient="records")