import os
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login,logout
from django.contrib.auth.decorators import login_required
from .omie_service import (listar_ops, consultar_produto,consultar_op,listar_locais_estoque,
consultar_pedido, extrair_numero_pedido, 
listar_lotes,listar_quarentena, listar_entradas_com_fornecedor, settings, 
buscar_cliente_cnpj,consultar_estrutura,processar_pedidos_etapa_20,criar_ordem_producao,
    criar_requisicao_compra, verificar_op_aberta,buscar_fornecedores)
from django.contrib import messages
from django.utils import timezone
from django.http import JsonResponse, HttpResponseForbidden
from django.views.decorators.csrf import csrf_exempt
from django.http import HttpResponse  
from django.core.paginator import Paginator
from django.core.mail import send_mail
import socket
from django.http import HttpResponse
import json
from .mysql_service import (
    datetime,
    inserir_inspecao,
    inserir_resultado_inspecao,
    salvar_conferencia_mysql,
    consultar_conferencias,
    salvar_controle_qualidade,
    salvar_observacao_op,
    salvar_apontamento,
    consultar_apontamentos,
    consultar_todos_pedidos,
    buscar_relatorio_mrp, 
    buscar_CRM, buscar_producao,
    buscar_posicao_estoque,
    salvar_setup,
    salvar_parada_sql,
    buscar_previsao_demanda,
    consulta_chao_fabrica,
    salvar_ordem_chao_fabrica,
    consulta_inspecoes,
    buscar_lote_validade,
    BuscarclassificacaoCliente,
    buscar_fin_dre,
    consultar_monitor_carga,
    consultar_acessos_portal,
    consultar_pedidos,
    BuscarAprovacaoMPQualidade,
    BuscarDetalhesInspecao,
    BuscarCabecalhoAprovacaoMPQualidade,
    buscarEstruturaProduto
)

from .services.financeiro.dre import classificar_dre
from django.core.cache import cache
from .status_service import interpretar_status
from collections import defaultdict
import pandas as pd
from io import BytesIO
from django.contrib.auth.models import User
import secrets
import string
from .email_service import enviar_email_boas_vindas, enviar_convite_reuniao
from .groq_service import gerar_relatorio_comercial, gerar_relatorio_producao
from .preparar_dados import preparar_dados_comercial, preparar_dados_producao
import markdown
from django.http import HttpResponse
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
from datetime import datetime
from .services.hostinger_calendar import buscar_reunioes

import base64
import hashlib

from cryptography.fernet import Fernet

from django.conf import settings

from .models import ContaHostinger,ReuniaoAgenda, ParticipanteReuniao, ParticipanteReuniao

from django.http import FileResponse
from .agente_comercial import agente_comercial
import logging

from .services.etiquetas_service import buscar_etiquetas


logger = logging.getLogger(__name__)

@login_required
def dashboard(request):

    return render(
        request,
        'dashboard.html'
    )
    
    
def home(request):

    ops = []

    ETAPAS = {
        "10": "Planejamento",
        "20": "Produzindo",
        "50": "Concluído",
        "60": "Armazenar/Expedir"
    }

    if request.method == 'POST':

        ultima_consulta = request.session.get('ultima_consulta')

        agora = timezone.now().timestamp()

        if ultima_consulta and (agora - ultima_consulta) < 3:

            messages.warning(
                request,
                'Aguarde 3 segundos antes de realizar uma nova consulta.'
            )

            return render(
                request,
                'home.html',
                {'ops': []}
            )

        request.session['ultima_consulta'] = agora

        etapa_filtro = request.POST.get('etapa')

        retorno = listar_ops()

        ops = retorno.get('cadastros', [])

        # adiciona o nome da etapa em todas as OPs
        produtos_cache = {}

        for op in ops:

            # ==========================================
            # ETAPA
            # ==========================================

            codigo = op['infAdicionais']['cEtapa']

            op['nome_etapa'] = ETAPAS.get(
                codigo,
                f"Etapa {codigo}"
            )

            # ==========================================
            # PRODUTO
            # ==========================================

            cod_produto = op['identificacao']['nCodProduto']

            if cod_produto not in produtos_cache:

                produto = consultar_produto(cod_produto)

                caracteristicas = produto.get(
                    'caracteristicas',
                    []
                )

                produtos_cache[cod_produto] = {

                    'descricao': produto.get(
                        'descricao',
                        str(cod_produto)
                    ),

                    'caracteristica': (
                        caracteristicas[0].get('cConteudo')
                        if caracteristicas
                        else None
                    ),

                    'peso_liq': produto.get(
                        'peso_liq'
                    ),

                    'peso_bruto': produto.get(
                        'peso_bruto'
                    )
                }

            # ==========================================
            # INFORMAÇÕES PARA O HTML
            # ==========================================

            op['nome_produto'] = produtos_cache[
                cod_produto
            ]['descricao']

            op['caracteristica'] = produtos_cache[
                cod_produto
            ]['caracteristica']

            op['peso_liq'] = produtos_cache[
                cod_produto
            ]['peso_liq']

            op['peso_bruto'] = produtos_cache[
                cod_produto
            ]['peso_bruto']


            # ==========================================
            # PESOS EM GRAMAS
            # ==========================================

            op['peso_liq_g'] = (
                round(op['peso_liq'] * 1000)
                if op['peso_liq'] is not None
                else None
            )

            op['peso_bruto_g'] = (
                round(op['peso_bruto'] * 1000)
                if op['peso_bruto'] is not None
                else None
            )

        # aplica o filtro se selecionado
        if etapa_filtro:

            ops = [
                op for op in ops
                if op['infAdicionais']['cEtapa'] == etapa_filtro
            ]

    return render(
        request,
        'home.html',
        {
            'ops': ops
        }
    )
    
    

def login_view(request):

    if request.method == 'POST':

        username = request.POST.get('username')
        password = request.POST.get('password')

        user = authenticate(
            request,
            username=username,
            password=password
        )

        if user is not None:
            login(request, user)
            return redirect('/')

    return render(request, 'login.html')


def login_destaque(request):
    caminho = settings.BASE_DIR / "pedidos" / "static" / "img" / "login_destaque.png"

    if not caminho.exists():
        return HttpResponse(status=404)

    return FileResponse(
        open(caminho, "rb"),
        content_type="image/png"
    )
    

def logout_view(request):
    logout(request)
    return redirect('/login/')



import traceback

from django.core.cache import cache
from django.shortcuts import render


def ficha_op(request, codigo_op):
    try:
        print("DEBUG 0: iniciando ficha_op")

        op = consultar_op(codigo_op)

        if 'identificacao' not in op:
            return render(
                request,
                'ficha_op.html',
                {
                    'erro': op.get(
                        'faultstring',
                        'Erro ao consultar OP'
                    )
                }
            )

        # Observação da OP
        observacao_op = op.get(
            'observacoes', {}
        ).get('cObs', '')

        # Busca descrição das matérias-primas
        produtos_cache = {}

        codigo_omie_pa = op['identificacao']['nCodProduto']

        produto_pa = consultar_produto(codigo_omie_pa)

        codigo_interno = produto_pa.get('codigo', '')

        for item in op.get('itensDetalhes', []):
            codigo = item['nIdProdutoMalha']

            if codigo not in produtos_cache:
                produto_mp = consultar_produto(codigo)

                produtos_cache[codigo] = {
                'codigo': produto_mp.get('codigo', str(codigo)),
                'descricao': produto_mp.get('descricao', ''),
                'unidade': produto_mp.get('unidade', ''),
                'peso_liq': produto_mp.get('peso_liq', 0),
                'peso_bruto': produto_mp.get('peso_bruto', 0),
                'altura': produto_mp.get('altura', 0),
                'largura': produto_mp.get('largura', 0),
                'profundidade': produto_mp.get('profundidade', 0),
            }

            item['codigo_produto'] = produtos_cache[codigo]['codigo']
            item['descricao_produto'] = produtos_cache[codigo]['descricao']
            item['unidade_produto'] = produtos_cache[codigo]['unidade']
            item['peso_liq'] = produtos_cache[codigo]['peso_liq']
            item['peso_bruto'] = produtos_cache[codigo]['peso_bruto']
            item['altura'] = produtos_cache[codigo]['altura']
            item['largura'] = produtos_cache[codigo]['largura']
            item['profundidade'] = produtos_cache[codigo]['profundidade']

        print("DEBUG 1: produtos carregados")

        # Locais de estoque
        locais = cache.get('locais_estoque')

        if not locais:
            locais = listar_locais_estoque()
            cache.set('locais_estoque', locais, 300)

        # Lotes
        lotes = cache.get('lotes_omie')

        if not lotes:
            lotes = listar_lotes()
            cache.set('lotes_omie', lotes, 300)

        print("DEBUG 2: locais e lotes carregados")
        print("TIPO locais:", type(locais))
        print("TIPO lotes:", type(lotes))

        # Mapa de locais
        mapa_locais = {}

        for local in locais.get('locaisEncontrados', []):
            mapa_locais[local['codigo_local_estoque']] = local['descricao']

        # Mapa de lotes
        mapa_lotes = {}

        for produto_lote in lotes.get('listaLotes', []):
            codigo_produto = produto_lote['ident']['nCodProd']

            if produto_lote.get('lotes'):
                lote = produto_lote['lotes'][0]

                mapa_lotes[codigo_produto] = {
                    'lote': lote.get('cNumLote', ''),
                    'validade': lote.get('dDataValidade', '')
                }
            else:
                mapa_lotes[codigo_produto] = {
                    'lote': '',
                    'validade': ''
                }

        print("DEBUG 3: mapas de locais e lotes montados")

        # Adiciona descrição do local, lote e validade aos itens
        for item in op.get('itensDetalhes', []):
            codigo_local = item.get('codigo_local_estoque')

            item['descricao_local'] = mapa_locais.get(
                codigo_local,
                str(codigo_local or '')
            )

            codigo = item['nIdProdutoMalha']

            dados_lote = mapa_lotes.get(codigo, {})

            item['lote'] = dados_lote.get('lote', '')
            item['validade'] = dados_lote.get('validade', '')

        print("DEBUG 4: itens enriquecidos")

        # Produto acabado e estrutura
        produto = consultar_produto(codigo_omie_pa)

        codigo_pa = codigo_omie_pa

        print("Código PA:", codigo_pa)

        estrutura = consultar_estrutura(codigo_pa)

        print("RETORNO ESTRUTURA:", repr(estrutura)[:3000])

        materias_primas = []
        embalagens = []

        mapa_tipo_produto = {
            int(item['idProdMalha']): item['tipoProdMalha']
            for item in estrutura.get('itens', [])
        }

        for item in op.get('itensDetalhes', []):
            codigo_produto = int(item['nIdProdutoMalha'])

            tipo_produto = mapa_tipo_produto.get(codigo_produto)

            if tipo_produto == '01':
                materias_primas.append(item)
            elif tipo_produto == '02':
                embalagens.append(item)

        print("MATÉRIAS-PRIMAS:", repr(materias_primas)[:3000])
        print("EMBALAGENS:", repr(embalagens)[:3000])

        # Calcula o peso total da batida e quantidade de cápsulas
        peso_batida_kg = 0
        quantidade_capsulas = 0

        for item in materias_primas:
            unidade = item.get('unidade_produto', '').upper()
            quantidade = float(item.get('nQtde', 0) or 0)
            descricao = item.get('descricao_produto', '').upper()

            if unidade == 'KG':
                peso_batida_kg += quantidade
            elif unidade == 'UN' and 'CAPSULA' in descricao:
                quantidade_capsulas += quantidade

        peso_por_capsula_mg = 0

        if quantidade_capsulas > 0:
            peso_por_capsula_mg = (
                peso_batida_kg * 1_000_000
            ) / quantidade_capsulas

        print("PESO DA BATIDA:", peso_batida_kg, "KG")
        print("QUANTIDADE DE CÁPSULAS:", quantidade_capsulas, "UN")
        print("PESO TEÓRICO POR CÁPSULA:", peso_por_capsula_mg, "MG")

        observacao_estrutura = (
            estrutura.get('observacoes', {})
            .get('obsRelevantes', '')
        )

        codigo_op_omie = op['identificacao']['cNumOP']

        # Consulta conferências uma única vez
        print("DEBUG 5: consultando conferências")

        conferencias = consultar_conferencias(codigo_op_omie)

        print("DEBUG 6: conferências retornaram")
        print("TIPO conferencias:", type(conferencias))

        apontamentos = consultar_apontamentos(codigo_op_omie)

        print("DEBUG 7: apontamentos retornaram")
        print("TIPO apontamentos:", type(apontamentos))
        print("RETORNO apontamentos:", repr(apontamentos)[:3000])

        # Mapa de apontamentos
        mapa_apontamentos = {}

        for apontamento in apontamentos:
            print("APONTAMENTO:", repr(apontamento))

            mapa_apontamentos[
                apontamento['etapa']
            ] = apontamento

        print("DEBUG 8: mapa_apontamentos montado")

        # Mapa de conferências
        mapa_conferencias = {}

        for conferencia in conferencias:
            mapa_conferencias[
                str(conferencia['codigo_produto'])
            ] = conferencia

        print("DEBUG 9: mapa_conferencias montado")

        # Marca itens conferidos
        for item in op.get('itensDetalhes', []):
            try:
                codigo_produto = str(item.get('codigo_produto', '')).strip()

                item['conferido'] = (
                    codigo_produto in mapa_conferencias
                )

            except (KeyError, TypeError, ValueError):
                print(
                    "ERRO AO MARCAR ITEM CONFERIDO:",
                    repr(item)
                )
                raise

        print("DEBUG 10: itens conferidos")

        # Lote do produto acabado
        dados_lote_pa = mapa_lotes.get(codigo_pa, {})

        lote_pa = dados_lote_pa.get('lote', '')
        validade_pa = dados_lote_pa.get('validade', '')

        print("DEBUG 11: lote e validade definidos")

        obs = op.get('observacoes', {}).get('cObs', '')

        nome_produto = produto.get(
            'descricao',
            codigo_omie_pa
        )

        ETAPAS = {
            "10": "Planejamento",
            "20": "Produzindo",
            "50": "Concluído",
            "60": "Armazenar/Expedir"
        }

        codigo_etapa = str(
            op.get('infAdicionais', {}).get('cEtapa', '')
        )

        nome_etapa = ETAPAS.get(codigo_etapa, codigo_etapa)

        ETAPAS_PRODUCAO = [
            "FRACIONAMENTO",
            "MISTURA",
            "ENVASE",
            "EXPEDICAO"
        ]

        MISTURADORES = [
            "Misturador de Pós 01",
            "Misturador de Cápsulas 01"
        ]

        MAQUINAS = [
            "Linha de Pós 01",
            "Linha de Cápsulas 01"
        ]

        print("DEBUG 12: variáveis prontas para renderizar")
        print("nome_produto:", repr(nome_produto))
        print("nome_etapa:", repr(nome_etapa))
        print("lote_pa:", repr(lote_pa))
        print("validade_pa:", repr(validade_pa))
        print("apontamentos:", repr(mapa_apontamentos))

        # Contexto do template
        contexto = {
            'op': op,
            'observacao_op': observacao_op,
            'nome_produto': nome_produto,
            'codigo_interno': codigo_interno,
            'nome_etapa': nome_etapa,
            'materias_primas': materias_primas,
            'embalagens': embalagens,
            'pedido': None,
            'numero_pedido': None,
            'lote_pa': lote_pa,
            'validade_pa': validade_pa,
            'etapas_producao': ETAPAS_PRODUCAO,
            'apontamentos': mapa_apontamentos,
            'maquinas': MAQUINAS,
            'misturadores': MISTURADORES,
            'observacao_estrutura': observacao_estrutura,
            'peso_batida_kg': peso_batida_kg,
            'quantidade_capsulas': quantidade_capsulas,
            'peso_por_capsula_mg': peso_por_capsula_mg,
        }

        print("DEBUG 13: contexto montado")
        print("CHAVES DO CONTEXTO:", list(contexto.keys()))
        print("DEBUG 14: iniciando render do template")

        return render(request, 'ficha_op.html', contexto)

    except Exception:
        print("ERRO COMPLETO NA VIEW ficha_op:")
        traceback.print_exc()
        raise

        
@csrf_exempt
def salvar_conferencia(request):

    if request.method == "POST":

        dados = json.loads(request.body)
        
        from datetime import datetime

        validade = None

        if dados['validade']:
            validade = datetime.strptime(
                dados['validade'],
                '%d/%m/%Y'
            ).date()
            
        validade_pa = None

        if dados['validade_pa']:
            validade_pa = datetime.strptime(
                dados['validade_pa'],
                '%d/%m/%Y'
            ).date()

        salvar_conferencia_mysql(
            codigo_op=dados['op'],
            codigo_produto=dados['produto'],
            descricao_produto=dados['descricao'],
            tipo=dados['tipo'],
            lote=dados['lote'],
            validade=validade,
            conferido=dados['conferido'],
            usuario=request.user.username,
            lote_pa = dados['lote_pa'],
            validade_pa = validade_pa,
            observacao = dados.get('observacao',''),
            limpeza_sala=dados.get('limpeza_sala'),
            limpeza_equipamento=dados.get('limpeza_equipamento')
            
        )

        print("Conferência salva!")

        return JsonResponse({
            "sucesso": True
        })

    return JsonResponse({
        "sucesso": False
    })
    
@csrf_exempt
def salvar_observacao(request):

    if request.method == "POST":

        dados = json.loads(request.body)

        salvar_observacao_op(
            codigo_op=dados['op'],
            observacao=dados['observacao'],
            usuario=request.user.username
        )

        return JsonResponse({
            "sucesso": True
        })

    return JsonResponse({
        "sucesso": False
    })
    

@csrf_exempt
def salvar_apontamento_view(request):

    try:

        if request.method == "POST":

            print("=" * 50)

            for campo, valor in request.POST.items():
                print(f"{campo} = {valor}")

            print("=" * 50)
            
            # ==========================================================
            # SETUP
            # ==========================================================

            hora_inicio_setup = request.POST.get("hora_inicio_setup")

            if hora_inicio_setup:

                salvar_setup(

                    codigo_op=request.POST.get("codigo_op"),

                    idMaquina=int(request.POST.get("id_maquina")),

                    hora_inicio=hora_inicio_setup,

                    hora_fim=request.POST.get("hora_fim_setup"),

                    usuario=request.user.username,

                    observacao=request.POST.get("observacao_setup")

                )
                
            # ==============================  
            # PARADAS DA OP
            # ==============================

            tipos_parada = request.POST.getlist("tipo_parada[]")
            motivos_parada = request.POST.getlist("motivo_parada[]")
            inicios_parada = request.POST.getlist("inicio_parada[]")
            fins_parada = request.POST.getlist("fim_parada[]")
            observacoes_parada = request.POST.getlist("observacao_parada[]")


            for tipo, motivo, inicio, fim, observacao in zip(
                tipos_parada,
                motivos_parada,
                inicios_parada,
                fins_parada,
                observacoes_parada
            ):

                if inicio:

                    salvar_parada_sql(
                        codigo_op=request.POST.get("codigo_op"),
                        tipo_parada=tipo,
                        motivo=motivo,
                        data_inicio=inicio,
                        data_fim=fim,
                        usuario=request.user.username,
                        observacao=observacao
                    )
            
            #Fracionamento    
            hora_inicio = request.POST.get("hora_inicio_fracionamento")
            if hora_inicio:
                
                salvar_apontamento(
                    
                    #idMaquina = 1 if request.POST.get("id_maquina") == "1" else 2,

                    codigo_op=request.POST.get("codigo_op"),

                    etapa="Fracionamento",

                    equipamento_limpo=True,

                    area_limpa=True,

                    mp_conferidas=True,

                    data_inicio=request.POST.get("hora_inicio_fracionamento"),

                    data_fim=request.POST.get("hora_fim_fracionamento"),

                    medida_prevista=request.POST.get("peso_previsto_fracionamento"),

                    medida_real=request.POST.get("peso_fracionado"),
                    
                    medida_perdas=0,

                    unidade="KG",

                    usuario=request.user.username,

                    observacao=request.POST.get("observacao_fracionamento")

                )
                
            #mistura
            hora_inicio = request.POST.get("hora_inicio_mistura")     
            if hora_inicio:

                salvar_apontamento(
                    
                   #idMaquina = 1 if request.POST.get("id_maquina") == "1" else 2,
                    
                    codigo_op=request.POST.get("codigo_op"),

                    etapa="Mistura",

                    equipamento_limpo=True,

                    area_limpa=True,

                    mp_conferidas=True,

                    data_inicio=request.POST.get("hora_inicio_mistura"),

                    data_fim=request.POST.get("hora_fim_mistura"),

                    medida_prevista=request.POST.get("peso_previsto_mistura"),

                    medida_real=request.POST.get("peso_obtido_mistura"),
                    
                    medida_perdas=0,

                    unidade="KG",

                    usuario=request.user.username,

                    observacao=request.POST.get("observacao_Mistura")

                )
                
            #Qualidade
            hora_inicio = request.POST.get("hora_inicio_qualidade")
            if hora_inicio:
                
            
                salvar_apontamento(
                    
                   #idMaquina = 1 if request.POST.get("id_maquina") == "1" else 2,

                    codigo_op=request.POST.get("codigo_op"),

                    etapa="Qualidade",

                    equipamento_limpo=True,

                    area_limpa=True,

                    mp_conferidas=True,
                    
                    medida_perdas=0,

                    data_inicio=request.POST.get("hora_inicio_qualidade"),

                    data_fim=request.POST.get("hora_fim_qualidade"),

                    usuario=request.user.username,

                    observacao=request.POST.get("observacao_qualidade")

                )
                
                
            #encapsulamento
            hora_inicio = request.POST.get("hora_inicio_encapsulamento")
            if hora_inicio:
                salvar_apontamento(
                    
                   #idMaquina = 1 if request.POST.get("id_maquina") == "1" else 2,

                    codigo_op=request.POST.get("codigo_op"),

                    etapa="encapsulamento",

                    equipamento_limpo=True,

                    area_limpa=True,

                    mp_conferidas=True,

                    data_inicio=request.POST.get("hora_inicio_encapsulamento"),

                    data_fim=request.POST.get("hora_fim_encapsulamento"),

                    medida_prevista=request.POST.get("quantidade_produzida_encapsulamento"),
                    
                    medida_perdas=0,

                    unidade="UN",

                    usuario=request.user.username,

                    observacao=request.POST.get("observacao_Encapsulamento")

                )
            
            #Envase           
            hora_inicio = request.POST.get("hora_inicio_envase")
            if hora_inicio:
                
                salvar_apontamento(
                    
                   #idMaquina = 1 if request.POST.get("id_maquina") == "1" else 2,

                    codigo_op=request.POST.get("codigo_op"),

                    etapa="Envase",

                    equipamento_limpo=True,

                    area_limpa=True,

                    mp_conferidas=True,

                    data_inicio=request.POST.get("hora_inicio_envase"),

                    data_fim=request.POST.get("hora_fim_envase"),

                    medida_prevista=request.POST.get("quantidade_produzida_envase"),

                    medida_real=request.POST.get("quantidade_expedida_envase"),

                    medida_perdas=0,

                    unidade="UN",

                    usuario=request.user.username,

                    observacao=request.POST.get("observacao_Envase")

                )
            

            return JsonResponse({
                "sucesso": True
            })

    except Exception as e:

        print(e)  # ou logger.exception(e)

        return JsonResponse({
            "sucesso": False,
            "erro": "Ocorreu um erro ao registrar o apontamento."
        })
        
        
        

    
    
def qualidade_home(request):
    

    return render(
        request,
        'qualidade_home.html'
    )
    


@login_required
def qualidade_home(request):

    data_inicial = request.GET.get(
        'data_inicial'
    )

    data_final = request.GET.get(
        'data_final'
    )

    entradas = []
    
    pendentes = 0
    aprovados = 0
    reprovados = 0

    if data_inicial and data_final:

        data_inicial = (
            data_inicial
            .split('-')
        )

        data_final = (
            data_final
            .split('-')
        )

        data_inicial = (
            f"{data_inicial[2]}/"
            f"{data_inicial[1]}/"
            f"{data_inicial[0]}"
        )

        data_final = (
            f"{data_final[2]}/"
            f"{data_final[1]}/"
            f"{data_final[0]}"
        )

        entradas = listar_entradas_com_fornecedor(
            data_inicial,
            data_final
        )
        
        pendentes = sum(
            1 for e in entradas
            if e["status"] == "Aguardando"
        )

        aprovados = sum(
            1 for e in entradas
            if e["status"] == "Aprovado"
        )

        reprovados = sum(
            1 for e in entradas
            if e["status"] == "Reprovado"
        )

    return render(
        request,
        'qualidade_home.html',
        {
            'entradas': entradas,
            'pendentes': pendentes,
            'aprovados': aprovados,
            'reprovados': reprovados,
        }
    )
    
     
@login_required
def estoque_home(request):

    ops = []

    ETAPAS = {
            "10": "Planejamento",
            "20": "Produzindo",
            "50": "Concluído",
            "60": "Armazenar/Expedir"
        }

    if request.method == 'POST':

        etapa_filtro = request.POST.get('etapa')

        retorno = listar_ops()

        ops = retorno.get('cadastros', [])

        produtos_cache = {}

        for op in ops:

            codigo = op['infAdicionais']['cEtapa']

            op['nome_etapa'] = ETAPAS.get(
                codigo,
                f"Etapa {codigo}"
            )

            cod_produto = op['identificacao']['nCodProduto']

            if cod_produto not in produtos_cache:

                produto = consultar_produto(cod_produto)

                produtos_cache[cod_produto] = produto.get(
                    'descricao',
                    str(cod_produto)
                )
                

            op['nome_produto'] = produtos_cache[cod_produto]
            

        if etapa_filtro:

            ops = [
                op for op in ops
                if op['infAdicionais']['cEtapa'] == etapa_filtro
            ]

    return render(
        request,
        'estoque_home.html',
        {
            'ops': ops
        }
    )
    
    
    
 
@login_required
def ficha_logistica(request, codigo_op):

    op = consultar_op(codigo_op)

    if 'identificacao' not in op:

        return render(
            request,
            'ficha_logistica.html',
            {
                'erro': 'Erro ao consultar OP'
            }
        )

    # ============================================================
    # BUSCA DESCRIÇÃO DOS PRODUTOS
    # ============================================================

    produtos_cache = {}
    
    codigo_omie_pa = op['identificacao']['nCodProduto']

    produto_pa = consultar_produto(codigo_omie_pa)

    codigo_interno = produto_pa.get('codigo', '') # Código interno do produto acabado

    for item in op.get('itensDetalhes', []):

        codigo = item['nIdProdutoMalha']

        if codigo not in produtos_cache:

            produto_mp = consultar_produto(codigo)

            produtos_cache[codigo] = {
            'codigo': produto_mp.get('codigo', str(codigo)),
            'descricao': produto_mp.get('descricao', ''),
            'unidade': produto_mp.get('unidade', ''),
            'peso_liq': produto_mp.get('peso_liq', 0),
            'peso_bruto': produto_mp.get('peso_bruto', 0),
            'altura': produto_mp.get('altura', 0),
            'largura': produto_mp.get('largura', 0),
            'profundidade': produto_mp.get('profundidade', 0),
        }
        
            item['codigo_produto'] = produtos_cache[codigo]['codigo']
            item['descricao_produto'] = produtos_cache[codigo]['descricao']
            item['unidade_produto'] = produtos_cache[codigo]['unidade']
            item['peso_liq'] = produtos_cache[codigo]['peso_liq']
            item['peso_bruto'] = produtos_cache[codigo]['peso_bruto']
            item['altura'] = produtos_cache[codigo]['altura']
            item['largura'] = produtos_cache[codigo]['largura']
            item['profundidade'] = produtos_cache[codigo]['profundidade']

    # ============================================================
    # PRODUTO ACABADO / ESTRUTURA
    # ============================================================

    codigo_pa = op['identificacao']['nCodProduto']

    estrutura = consultar_estrutura(codigo_pa)


    # ============================================================
    # MAPA DO TIPO DO PRODUTO
    #
    # 01 = Matéria-prima
    # 02 = Embalagem
    # ============================================================

    mapa_tipo_produto = {
        int(item['idProdMalha']): item['tipoProdMalha']
        for item in estrutura.get('itens', [])
    }


    # ============================================================
    # LOCAIS DE ESTOQUE
    # ============================================================

    locais = listar_locais_estoque()

    mapa_locais = {}

    for local in locais.get(
        'locaisEncontrados',
        []
    ):

        mapa_locais[
            local['codigo_local_estoque']
        ] = local['descricao']


    # ============================================================
    # LOTES
    # ============================================================

    lotes = listar_lotes()

    mapa_lotes = {}

    for produto_lote in lotes.get(
        'listaLotes',
        []
    ):

        codigo_produto = (
            produto_lote['ident']['nCodProd']
        )

        if produto_lote.get('lotes'):

            lote = produto_lote['lotes'][0]

            mapa_lotes[codigo_produto] = {
                'lote': lote.get(
                    'cNumLote',
                    ''
                ),
                'validade': lote.get(
                    'dDataValidade',
                    ''
                )
            }

        else:

            mapa_lotes[codigo_produto] = {
                'lote': '',
                'validade': ''
            }


    # ============================================================
    # CLASSIFICAÇÃO DOS ITENS
    # ============================================================

    materias_primas = []
    embalagens = []

    for item in op.get(
        'itensDetalhes',
        []
    ):

        # Descrição do local
        item['descricao_local'] = mapa_locais.get(
            item['codigo_local_estoque'],
            str(item['codigo_local_estoque'])
        )


        # Lote
        codigo = item['nIdProdutoMalha']

        item['lote'] = mapa_lotes.get(
            codigo,
            {}
        ).get(
            'lote',
            ''
        )


        # Validade
        item['validade'] = mapa_lotes.get(
            codigo,
            {}
        ).get(
            'validade',
            ''
        )


        # ========================================================
        # CLASSIFICA PELO TIPO DA ESTRUTURA
        # ========================================================

        codigo_produto = int(
            item['nIdProdutoMalha']
        )

        tipo_produto = mapa_tipo_produto.get(
            codigo_produto
        )

        if tipo_produto == '01':

            materias_primas.append(item)

        elif tipo_produto == '02':

            embalagens.append(item)


    # ============================================================
    # RENDER
    # ============================================================

    return render(
        request,
        'ficha_logistica.html',
        {
            'op': op,
            
            'nome_produto': produto_pa.get('descricao', ''),
            
            'codigo_interno': codigo_interno,

            'materias_primas': materias_primas,

            'embalagens': embalagens,

            'lote_pa': '',

            'validade_pa': '',

            'etapas_producao': []
        }
    )
    
@login_required
def ficha_qualidade(request, codigo_produto,codigo_op):
    
    
    op = consultar_op(codigo_op)
    

@login_required
def qualidade_inspecao(request, cod_prod):

    data_inicial = request.GET.get("data_inicial")
    data_final = request.GET.get("data_final")
    lote = request.GET.get("lote")

    # Garante que as datas existam
    if not data_inicial or not data_final:
        return redirect("qualidade_home")

    # Converte YYYY-MM-DD para DD/MM/YYYY
    partes = data_inicial.split("-")
    data_inicial_formatada = (
        f"{partes[2]}/"
        f"{partes[1]}/"
        f"{partes[0]}"
    )

    partes = data_final.split("-")
    data_final_formatada = (
        f"{partes[2]}/"
        f"{partes[1]}/"
        f"{partes[0]}"
    )

    entradas = listar_entradas_com_fornecedor(
        data_inicial_formatada,
        data_final_formatada
    )

    item = None

    # Produto + LOTE selecionado
    for entrada in entradas:
        if entrada["cod_prod"] == cod_prod:
            if entrada.get("lote") == lote:
                item = entrada
                break

    if item is None:
        return render(
            request,
            "qualidade_ficha.html",
            {
                "item": {
                    "cod_prod": cod_prod,
                    "descricao": "",
                    "fornecedor": "",
                    "codigo_fornecedor": "",
                    "quantidade": "",
                    "data": "",
                    "lote": lote or "",
                    "fabricacao": "",
                    "validade": ""
                },
                "erro": "Não foi possível localizar o lote. Refaça a pesquisa."
            }
        )

     # Consulta o cadastro do produto na Omie
    produto = consultar_produto(cod_prod)

    try:
        tipo_item = int(produto.get("tipoItem") or 0)
    except (ValueError, TypeError, AttributeError):
        tipo_item = 0

    # Define o formulário conforme o tipo do produto
    if tipo_item == 1:
        template = "qualidade_ficha.html"
    elif tipo_item > 1:
        template = "qualidade_ficha_embalagem.html"
    else:
        return render(
            request,
            "qualidade_ficha.html",
            {
                "item": item,
                "erro": (
                    "Não foi possível identificar o tipo do produto "
                    "na Omie. Verifique o cadastro antes de continuar."
                ),
                "data_inicial": data_inicial,
                "data_final": data_final,
            }
        )

    return render(
        request,
        template,
        {
            "item": item,
            "data_inicial": data_inicial,
            "data_final": data_final,
        }
    )
    
    
@login_required
def salvar_inspecao(request):
    if request.method != "POST":
        return redirect("qualidade_home")

    # ==========================================================
    # 1. IDENTIFICAR O TIPO DE INSPEÇÃO
    # ==========================================================
    tipo_inspecao = (
        request.POST.get("tipo_inspecao") or "MATERIA_PRIMA"
    ).strip().upper()

    if tipo_inspecao == "EMBALAGEM":
        codigo_for = "FOR-020-002"
        ids_parametros = range(14, 25)
    else:
        tipo_inspecao = "MATERIA_PRIMA"
        codigo_for = "FOR-020-000"
        ids_parametros = range(1, 14)

    codigo_produto = request.POST.get("codigo_produto")
    codigo_fornecedor = request.POST.get("codigo_fornecedor")
    qtdd = request.POST.get("qtdd")
    lote = request.POST.get("lote")

    # ==========================================================
    # 2. FUNÇÕES AUXILIARES
    # ==========================================================
    def converter_data(valor):
        if not valor:
            return None

        valor = valor.strip()

        for formato in ("%d/%m/%Y", "%Y-%m-%d"):
            try:
                return datetime.strptime(valor, formato).date()
            except ValueError:
                continue

        raise ValueError(f"Data inválida: {valor}")

    def converter_conformidade(valor):
        if valor is None or valor.strip() == "":
            return None

        valor = valor.strip().lower()

        if valor in ("1", "true", "sim", "conforme"):
            return 1

        if valor in ("0", "false", "não", "nao", "não conforme",
                     "nao conforme", "nao_conforme"):
            return 0

        return None
    from urllib.parse import urlencode
    def voltar_inspecao():
        parametros_url = {
            "data_inicial": request.POST.get("data_inicial", ""),
            "data_final": request.POST.get("data_final", ""),
        }

        if lote:
            parametros_url["lote"] = lote

        return redirect(
            f"/qualidade/inspecao/{codigo_produto}/"
            f"?{urlencode(parametros_url)}"
        )

    # ==========================================================
    # 3. VALIDAR E CONVERTER DATAS
    # ==========================================================
    try:
        data_recebimento = converter_data(
            request.POST.get("data_recebimento")
        )
        data_fabricacao = converter_data(
            request.POST.get("data_fabricacao")
        )
        data_validade = converter_data(
            request.POST.get("data_validade")
        )
        data = converter_data(request.POST.get("data"))

    except ValueError as erro:
        messages.error(request, str(erro))
        return voltar_inspecao()

    # ==========================================================
    # 4. VALIDAR HORÁRIOS
    # ==========================================================
    hora_inicio = request.POST.get("hora_inicio") or ""
    hora_fim = request.POST.get("hora_fim") or ""
    hora_atual = datetime.now().strftime("%H:%M")

    if hora_inicio and hora_inicio > hora_atual:
        messages.error(
            request,
            "A hora de início não pode ser maior que a hora atual."
        )
        return voltar_inspecao()

    if hora_inicio and hora_fim and hora_fim < hora_inicio:
        messages.error(
            request,
            "A hora de término não pode ser menor que a hora de início."
        )
        return voltar_inspecao()

    # ==========================================================
    # 5. DADOS GERAIS DA INSPEÇÃO
    # ==========================================================
    parecer = request.POST.get("parecer")
    motivo = request.POST.get("motivo")
    observacoes = request.POST.get("observacoes")
    responsavel = request.POST.get("responsavel")

    # ==========================================================
    # 6. GRAVAR CABEÇALHO EM tabInpecaoQualidade
    # ==========================================================
    id_inspecao = inserir_inspecao(
        codigo_for=codigo_for,
        revisao="00",
        data_vigente="2026-05-27",
        codigo_produto=codigo_produto,
        codigo_fornecedor=codigo_fornecedor,
        qtdd=qtdd,
        data_recebimento=data_recebimento,
        status="Concluído",
        lote=lote,
        data_fabricacao=data_fabricacao,
        data_validade=data_validade,
        data=data,
        hora_inicio=hora_inicio or None,
        hora_fim=hora_fim or None,
        parecer=parecer,
        motivo=motivo,
        observacoes=observacoes,
        responsavel=responsavel,
    )

    # ==========================================================
    # 7. PREPARAR PARÂMETROS DE MATÉRIA-PRIMA
    # ==========================================================
    if tipo_inspecao == "MATERIA_PRIMA":
        parametros = [
            (1, "", request.POST.get("embalagem"), None),
            (2, "", request.POST.get("umidade_visual"), None),
            (3, "", request.POST.get("avarias"), None),
            (4, "", request.POST.get("identificacao"), None),
            (5, "", request.POST.get("lacre"), None),

            (6, request.POST.get("aspecto"),
             request.POST.get("aspecto_conf"), None),

            (7, request.POST.get("cor"),
             request.POST.get("cor_conf"), None),

            (8, request.POST.get("odor"),
             request.POST.get("odor_conf"), None),

            (9, request.POST.get("materiais"),
             request.POST.get("materiais_conf"), None),

            (10, request.POST.get("densidade"),
             request.POST.get("densidade_conf"), None),

            (11, request.POST.get("umidade"),
             request.POST.get("umidade_conf"), None),

            (12, request.POST.get("solubilidade"),
             request.POST.get("solubilidade_conf"), None),

            (13, request.POST.get("ph"),
             request.POST.get("ph_conf"), None),
        ]

    # ==========================================================
    # 8. PREPARAR PARÂMETROS DE EMBALAGEM
    # ==========================================================
    else:
        campos_embalagem = [
            (14, "altura"),
            (15, "diametro_corpo"),
            (16, "diametro_corpo_2"),
            (17, "peso"),
            (18, "capacidade"),
            (19, "variacao_cor"),
            (20, "sujidade"),
            (21, "fechamento"),
            (22, "selo"),
            (23, "peso_2"),
            (24, "capacidade_2"),
        ]

        parametros = []

        for id_parametro, prefixo in campos_embalagem:
            resultado = request.POST.get(
                f"{prefixo}_resultado"
            )

            conformidade = request.POST.get(
                f"{prefixo}_conformidade"
            )

            especificacao = request.POST.get(
                f"{prefixo}_especificacao"
            )

            observacao_parametro = (
                f"Especificação: {especificacao.strip()}"
                if especificacao and especificacao.strip()
                else None
            )

            parametros.append((
                id_parametro,
                resultado,
                conformidade,
                observacao_parametro,
            ))

    # ==========================================================
    # 9. GRAVAR RESULTADOS EM tabResultadoInspecao
    # ==========================================================
    for id_parametro, resultado, conforme, observacao in parametros:
        inserir_resultado_inspecao(
            id_inspecao=id_inspecao,
            id_parametro=id_parametro,
            resultado=resultado,
            conforme=converter_conformidade(conforme),
            observacao=observacao,
        )

    print(
        f"Inspeção {tipo_inspecao} salva. "
        f"ID: {id_inspecao} | Formulário: {codigo_for}"
    )

    # ==========================================================
    # 10. ENVIAR E-MAIL SOMENTE PARA PARECER APROVADO
    # ==========================================================
    if str(parecer or "").strip() == "1":
        try:
            send_mail(
                subject=(
                    f"Produto aprovado na inspeção - {codigo_produto}"
                ),
                message=(
                    "Um produto foi aprovado na inspeção de qualidade.\n\n"
                    f"Tipo de inspeção: {tipo_inspecao}\n"
                    f"Formulário: {codigo_for}\n"
                    f"Código do produto: {codigo_produto}\n"
                    f"Fornecedor: {codigo_fornecedor}\n"
                    f"Quantidade: {qtdd}\n"
                    f"Lote: {lote}\n"
                    f"Data de recebimento: {data_recebimento}\n"
                    f"Data de fabricação: {data_fabricacao}\n"
                    f"Data de validade: {data_validade}\n"
                    f"Responsável: {responsavel}\n"
                    f"Observações: {observacoes or 'Nenhuma'}\n"
                    f"ID da inspeção: {id_inspecao}"
                ),
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[settings.EMAIL_LOGISTICA],
                fail_silently=False,
            )

            print("E-mail enviado para a logística.")

        except Exception as erro:
            print(f"Falha no envio do e-mail: {erro}")

    # ==========================================================
    # 11. RETORNAR À TELA DA INSPEÇÃO
    # ==========================================================
    messages.success(
        request,
        f"Inspeção {codigo_for} salva com sucesso."
    )

    return voltar_inspecao()
    
    
@login_required
def pedidos(request):

    numero_pedido = request.GET.get("pedido")
    status_filtro = request.GET.get("status")

    try:
        lista_pedidos = consultar_todos_pedidos()
    except Exception:
        logger.exception("Erro ao consultar pedidos")
        raise

    pedidos_processados = []

    for pedido in lista_pedidos:

        status = interpretar_status(
            pedido["descricao_etapa"],
            pedido["status_producao"],
        )

        pedido["titulo"] = status["titulo"]
        pedido["descricao"] = status["descricao"]
        pedido["cor"] = status["cor"]

        pedidos_processados.append(pedido)

    # FILTRO PELO NÚMERO DO PEDIDO
    if numero_pedido:
        pedidos_processados = [
            pedido
            for pedido in pedidos_processados
            if str(pedido["numero_pedido"]) == numero_pedido
        ]

    # FILTRO POR STATUS
    if status_filtro:
        pedidos_processados = [
            pedido
            for pedido in pedidos_processados
            if pedido["titulo"] == status_filtro
        ]

    # PAGINAÇÃO
    paginator = Paginator(
        pedidos_processados,
        50
    )

    pagina = request.GET.get("page")

    pedidos_paginados = paginator.get_page(pagina)

    return render(
        request,
        "pedidos.html",
        {
            "pedidos": pedidos_paginados,
            "status_selecionado": status_filtro,
            "pedido_pesquisado": numero_pedido,
        }
    )
    
    
def relatorio_mrp_view(request):

    dados_mrp = buscar_relatorio_mrp()

    pedidos_agrupados = defaultdict(list)

    for registro in dados_mrp:
        pedidos_agrupados[registro["numero_pedido"]].append(registro)

    pedidos = []

    for numero_pedido, registros_pedido in pedidos_agrupados.items():

        produtos_agrupados = defaultdict(list)

        for registro in registros_pedido:

            chave_produto = (
                registro.get("codigo"),
                registro.get("descricao")
            )

            produtos_agrupados[chave_produto].append(registro)

        produtos = []

        for (codigo_produto, descricao_produto), itens_produto in produtos_agrupados.items():

            produtos.append({

                "codigo": codigo_produto,

                "descricao": descricao_produto,

                "quantidade": itens_produto[0]["quantidade"],

                "unidade": itens_produto[0].get("unidade"),

                "numero_op": ", ".join(sorted(set(
                    str(item["numero_op"])
                    for item in itens_produto
                    if item.get("numero_op")
                ))),

                "quantidade_componentes": len(itens_produto),

                "itens": itens_produto

            })

        pedidos.append({

            "razao_social": registros_pedido[0].get("razao_social"),

            "numero_pedido": numero_pedido,

            "data_previsao": registros_pedido[0].get("data_previsao"),

            "quantidade_ops": len(set(
                item.get("numero_op")
                for item in registros_pedido
                if item.get("numero_op")
            )),

            "quantidade_componentes": len(registros_pedido),

            "produtos": produtos

        })

    context = {
        "pedidos": pedidos
    }

    return render(
        request,
        "relatorio_mrp.html",
        context
    )
    
def exportar_mrp_excel(request):

    dados_mrp = buscar_relatorio_mrp()

    df = pd.DataFrame(dados_mrp)

    # Converte colunas numéricas para número
    colunas_numericas = [
        "quantidade",
        "necessidade_componente",
        "estoque_atual",
        "saldo_provisionado"
    ]

    for coluna in colunas_numericas:
        if coluna in df.columns:
            df[coluna] = pd.to_numeric(
                df[coluna],
                errors="coerce"
            )

    # Ordenação
    df = df.sort_values(
        by=[
            "data_previsao",
            "numero_pedido",
            "codigo"
        ],
        ascending=[True, True, True]
    )

    # Ordem das colunas
    df = df[
        [
            "codigo_produto_malha",
            "descricao_produto_malha",
            "data_previsao",
            "numero_pedido",
            "razao_social",
            "codigo",
            "descricao",
            "quantidade",
            "unidade",
            "numero_op",
            "necessidade_componente",
            "estoque_atual",
            "saldo_provisionado"
        ]
    ]

    # Renomeia cabeçalhos
    df.rename(columns={
        "codigo_produto_malha": "Código Componente",
        "descricao_produto_malha": "Componente",
        "data_previsao": "Data Prevista",
        "numero_pedido": "Pedido",
        "razao_social": "Cliente",
        "codigo": "Código Produto",
        "descricao": "Produto",
        "quantidade": "Quantidade",
        "unidade": "Unidade",
        "numero_op": "OP",
        "necessidade_componente": "Necessidade",
        "estoque_atual": "Estoque Atual",
        "saldo_provisionado": "Saldo Projetado"
    }, inplace=True)

    output = BytesIO()

    with pd.ExcelWriter(
        output,
        engine="openpyxl"
    ) as writer:

        df.to_excel(
            writer,
            index=False,
            sheet_name="MRP"
        )

        worksheet = writer.sheets["MRP"]

        # Formatação numérica
        colunas_decimais = [
            "Quantidade",
            "Necessidade",
            "Estoque Atual",
            "Saldo Projetado"
        ]

        for coluna in worksheet.iter_cols():

            nome_coluna = coluna[0].value

            if nome_coluna in colunas_decimais:

                for cell in coluna[1:]:

                    if isinstance(cell.value, (int, float)):

                        # Até 2 casas decimais
                        # sem zeros desnecessários
                        cell.number_format = "#,##0.##"

        # Ajusta automaticamente a largura das colunas
        for coluna in worksheet.columns:

            maior = 0

            for cell in coluna:

                if cell.value is not None:
                    maior = max(
                        maior,
                        len(str(cell.value))
                    )

            letra = coluna[0].column_letter

            worksheet.column_dimensions[
                letra
            ].width = maior + 3

        # Congela a primeira linha
        worksheet.freeze_panes = "A2"

    output.seek(0)

    response = HttpResponse(
        output.getvalue(),
        content_type=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        )
    )

    response["Content-Disposition"] = (
        'attachment; filename="relatorio_mrp.xlsx"'
    )

    return response


from django.http import HttpResponse

def teste_socket(request):
    try:
        with socket.create_connection(("smtp.gmail.com", 465), timeout=10):
            return HttpResponse("Gmail OK")
    except Exception as e:
        return HttpResponse(f"{type(e).__name__}: {e}")


def password_reset_view(request):

    if request.method == "POST":
        return redirect("password_reset_done")

    return render(request, "password_reset.html")

import re   

def limpar_documento(documento):
    if not documento:
        return ""
    return re.sub(r"\D", "", documento)


def gerar_senha(tamanho=10):

    caracteres = (
        string.ascii_letters +
        string.digits +
        "!@#$%&*"
    )

    return "".join(
        secrets.choice(caracteres)
        for _ in range(tamanho)
    )


@login_required
def criar_acesso_cliente(request):

    cliente = None

    if request.method == "POST":

        if "buscar" in request.POST:

            cnpj = limpar_documento(request.POST.get("cnpj"))

            cliente = buscar_cliente_cnpj(cnpj)

        elif "criar" in request.POST:

            cnpj = limpar_documento(request.POST.get("cnpj"))
            email = request.POST.get("email")

            cliente = buscar_cliente_cnpj(cnpj)

            if User.objects.filter(username=cnpj).exists():

                messages.error(
                    request,
                    "Este cliente já possui acesso."
                )

            else:

                senha = gerar_senha()

                User.objects.create_user(
                    username=cnpj,
                    email=email,
                    password=senha
                )
                
                

                cliente["cnpj_cpf"] = cnpj

                try:
                    enviar_email_boas_vindas(
                        cliente,
                        email,
                        senha
                    )

                    messages.success(
                        request,
                        "Usuário criado com sucesso! As credenciais foram enviadas por e-mail."
                    )

                except Exception as e:

                    messages.warning(
                        request,
                        f"Usuário criado, porém ocorreu um erro ao enviar o e-mail: {e}"
                    )

    return render(
        request,
        "criar_acesso_cliente.html",
        {
            "cliente": cliente
        }
    )
    
    
def indicadores_view(request):
    return render(request, "indicadores/indicadores.html")
    
    
def analise_comercial(request):

    registros = buscar_CRM()

    dados = preparar_dados_comercial(registros)

    analise = gerar_relatorio_comercial(dados)

    html = markdown.markdown(
        analise,
        extensions=["tables", "fenced_code"]
    )

    return HttpResponse(html)


def analise_producao(request):

    registros = buscar_producao()

    dados = preparar_dados_producao(registros)

    analise = gerar_relatorio_producao(dados)

    html = markdown.markdown(
        analise,
        extensions=["tables", "fenced_code"]
    )

    return HttpResponse(html)


def posicao_estoque_view(request):

    nome_estoque = request.GET.get("estoque", "").strip()

    dados = buscar_posicao_estoque(nome_estoque)

    estoques = sorted(
        set(
            item["nome_estoque"]
            for item in dados
            if item.get("nome_estoque")
        )
    )

    contexto = {
        "dados": dados,
        "estoques": estoques,
        "estoque_selecionado": nome_estoque,
    }

    return render(
        request,
        "relatorios/posicao_estoque.html",
        contexto
    )


def exportar_posicao_estoque_excel(request):
    """
    Exporta a posição de estoque para Excel.
    Respeita o filtro de estoque aplicado.
    """

    # Recupera o mesmo filtro utilizado na tela
    nome_estoque = request.GET.get("estoque", "").strip()

    # Busca os dados
    dados = buscar_posicao_estoque(nome_estoque)

    # Converte para DataFrame
    df = pd.DataFrame(dados)

    # Cria resposta Excel
    response = HttpResponse(
        content_type=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        )
    )

    response["Content-Disposition"] = (
        'attachment; filename="posicao_estoque.xlsx"'
    )

    # Exporta
    df.to_excel(
        response,
        index=False,
        sheet_name="Posição Estoque"
    )

    return response


def relatorios_diversos(request):

    return render(
        request,
        "relatorios/relatorios_diversos.html"
    )
    
    
def previsao_demanda(request):

    status = request.GET.get("Status")
    Temperatura = request.GET.get("Temperatura")
    previsao = request.GET.get("Previsão")

    dados = buscar_previsao_demanda(
        status=status,
        Temperatura=Temperatura,
        previsao=previsao
    )

    # Valores disponíveis para os filtros
    todos_dados = buscar_previsao_demanda()

    status_lista = sorted(
        set(
            item["Status"]
            for item in todos_dados
            if item.get("Status")
        )
    )

    temperatura_lista = sorted(
        set(
            item["Temperatura"]
            for item in todos_dados
            if item.get("Temperatura")
        )
    )

    previsao_lista = sorted(
    set(
            item["Previsão"].strftime("%Y-%m-%d")
            for item in todos_dados
            if item.get("Previsão")
        )
    )

    return render(
        request,
        "relatorios/previsao_demanda.html",
        {
            "dados": dados,
            "status_lista": status_lista,
            "temperatura_lista": temperatura_lista,
            "previsao_lista": previsao_lista,
        }
    )
    
    
def exportar_previsao_demanda_excel(request):

    # ==========================================
    # RECEBE OS FILTROS DA TELA
    # ==========================================

    status = request.GET.get("Status")
    Temperatura = request.GET.get("Temperatura")
    previsao = request.GET.get("Previsão")


    # ==========================================
    # BUSCA OS DADOS USANDO A MESMA FUNÇÃO
    # DO RELATÓRIO
    # ==========================================

    dados = buscar_previsao_demanda(
        status=status,
        Temperatura=Temperatura,
        previsao=previsao
    )


    # ==========================================
    # CRIA O ARQUIVO EXCEL
    # ==========================================

    workbook = Workbook()

    worksheet = workbook.active

    worksheet.title = "Previsão de Demanda"


    # ==========================================
    # COLUNAS DA VIEW
    # ==========================================

    colunas = [
        "DataInclusão",
        "Cliente",
        "Previsão",
        "Produto",
        "Temperatura",
        "Fase",
        "Status",
        "Valor",
        "SLA",
    ]


    # ==========================================
    # CABEÇALHO
    # ==========================================

    for numero_coluna, nome_coluna in enumerate(colunas, start=1):

        celula = worksheet.cell(
            row=1,
            column=numero_coluna,
            value=nome_coluna
        )

        celula.font = Font(
            bold=True,
            color="FFFFFF"
        )

        celula.fill = PatternFill(
            fill_type="solid",
            fgColor="0D3B66"
        )

        celula.alignment = Alignment(
            horizontal="center",
            vertical="center"
        )


    # ==========================================
    # DADOS
    # ==========================================

    for numero_linha, item in enumerate(dados, start=2):

        for numero_coluna, nome_coluna in enumerate(colunas, start=1):

            valor = item.get(nome_coluna)

            celula = worksheet.cell(
                row=numero_linha,
                column=numero_coluna,
                value=valor
            )

            celula.alignment = Alignment(
                vertical="top"
            )


    # ==========================================
    # FORMATAÇÃO DAS DATAS
    # ==========================================

    for linha in range(2, worksheet.max_row + 1):

        worksheet.cell(
            row=linha,
            column=1
        ).number_format = "dd/mm/yyyy"


        worksheet.cell(
            row=linha,
            column=3
        ).number_format = "dd/mm/yyyy"


    # ==========================================
    # LARGURA DAS COLUNAS
    # ==========================================

    larguras = {
        1: 16,   # DataInclusão
        2: 40,   # Cliente
        3: 16,   # Previsão
        4: 40,   # Produto
        5: 16,   # Temperatura
        6: 25,   # Fase
        7: 16,   # Status
        8: 18,   # Valor
        9: 16,   # SLA
    }


    for numero_coluna, largura in larguras.items():

        worksheet.column_dimensions[
            get_column_letter(numero_coluna)
        ].width = largura


    # ==========================================
    # CONGELA O CABEÇALHO
    # ==========================================

    worksheet.freeze_panes = "A2"


    # ==========================================
    # FILTRO AUTOMÁTICO DO EXCEL
    # ==========================================

    if worksheet.max_row > 1:

        worksheet.auto_filter.ref = worksheet.dimensions


    # ==========================================
    # RESPOSTA PARA DOWNLOAD
    # ==========================================

    resposta = HttpResponse(
        content_type=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        )
    )


    data_atual = datetime.now().strftime("%Y-%m-%d")


    resposta["Content-Disposition"] = (
        f'attachment; filename="previsao_demanda_{data_atual}.xlsx"'
    )


    workbook.save(resposta)


    return resposta
    
    
    
    
def qualidade_controle(request):

    ops = listar_ops()

    for op in ops.get("cadastros", []):

        codigo_produto = op["identificacao"]["nCodProduto"]

        produto = consultar_produto(codigo_produto)
        

        op["nome_produto"] = produto.get("descricao", "Produto não encontrado")
        
        
        op["codigo_produto"] = produto.get(
            "codigo",
            ""
        )

        op["peso_liq"] = produto.get(
            "peso_liq"
        )

        op["peso_bruto"] = produto.get(
            "peso_bruto"
        )
        
        # Característica do produto
        caracteristicas = produto.get("caracteristicas", [])
        
        op["caracteristica"] = (
            caracteristicas[0].get("cConteudo")
            if caracteristicas
            else None
        )
        
        

    return render(
        request,
        "controle_ops.html",
        {
            "ops": ops
        }
    )

    

from decimal import Decimal


def controle_peso(request):

    # ==========================================================
    # SALVAR CONTROLE DE QUALIDADE
    # ==========================================================

    if request.method == "POST":

        try:

            dados = json.loads(request.body)

            codigo_op = dados.get("codigo_op")
            codigo_produto = dados.get("codigo_produto")
            produto = dados.get("produto")

            data_controle = dados.get("data_controle")
            responsavel = dados.get("responsavel")

            peso_nominal = dados.get("peso_nominal")
            peso_minimo = dados.get("peso_minimo")
            peso_maximo = dados.get("peso_maximo")

            observacao = dados.get("observacao")

            inspecoes = dados.get("inspecoes", [])

            ids_salvos = []


            # ==================================================
            # SALVA CADA INSPEÇÃO
            # ==================================================

            for inspecao in inspecoes:

                controle_id = salvar_controle_qualidade(

                    codigo_op=codigo_op,
                    codigo_produto=codigo_produto,
                    produto=produto,

                    data_controle=data_controle,
                    responsavel=responsavel,

                    peso_nominal=peso_nominal,
                    peso_minimo=peso_minimo,
                    peso_maximo=peso_maximo,

                    numero_inspecao=inspecao.get(
                        "numero_inspecao"
                    ),

                    horario=inspecao.get(
                        "horario"
                    ),

                    media_peso=inspecao.get(
                        "media_peso"
                    ),

                    embalagem=inspecao.get(
                        "embalagem"
                    ),

                    selagem=inspecao.get(
                        "selagem"
                    ),

                    rotulagem=inspecao.get(
                        "rotulagem"
                    ),

                    codificacao=inspecao.get(
                        "codificacao"
                    ),

                    lacre=inspecao.get(
                        "lacre"
                    ),

                    resultado=inspecao.get(
                        "resultado"
                    ),

                    motivo=inspecao.get(
                        "motivo"
                    ),

                    observacao=observacao,

                    pesagens=inspecao.get(
                        "pesagens",
                        []
                    )
                )

                ids_salvos.append(controle_id)


            return JsonResponse({
                "sucesso": True,
                "ids": ids_salvos
            })


        except Exception as e:

            print(
                "❌ ERRO AO SALVAR CONTROLE DE QUALIDADE:"
            )

            print(e)

            return JsonResponse(
                {
                    "sucesso": False,
                    "erro": str(e)
                },
                status=500
            )


    # ==========================================================
    # GET — ABRIR CONTROLE DE PESO
    # ==========================================================

    numero_op = request.GET.get("op")

    ops = listar_ops()

    for op in ops.get("cadastros", []):

        if op["identificacao"]["cNumOP"] == numero_op:

            codigo_produto = op["identificacao"]["nCodProduto"]

            produto = consultar_produto(codigo_produto)
            
            inspecoes = consulta_inspecoes(numero_op)

            total_inspecoes = sum(item["total"] for item in inspecoes)

            conformes = sum(
                item["total"] for item in inspecoes
                if item["resultado"] == "CONFORME"
            )

            nao_conformes = sum(
                item["total"] for item in inspecoes
                if item["resultado"] == "NAO_CONFORME"
            )
            
            caracteristicas = produto.get("caracteristicas", [])

            op["caracteristica"] = (
                caracteristicas[0].get("cConteudo", "").strip().upper()
                if caracteristicas
                else ""
            )

            op["quantidade_amostras"] = (
                20 if op["caracteristica"] == "CAPSULA" else 10
            )

            op["nome_produto"] = produto.get(
                "descricao",
                "Produto não encontrado"
            )

            op["codigo_produto"] = produto.get(
                "codigo",
                ""
            )

            print(
                f"Produto: {op['nome_produto']}, "
                f"Código: {op['codigo_produto']}"
            )


            # ==========================================
            # PESOS DO PRODUTO
            # Omie retorna em KG
            # ==========================================

            peso_liq = produto.get("peso_liq") or 0
            peso_bruto = produto.get("peso_bruto") or 0


            # Converter KG -> GRAMAS

            op["peso_liq_g"] = (
                float(peso_liq) * 1000
            )

            op["tara_g"] = (
                float(peso_bruto) * 1000
            )


            # ==========================================
            # TOLERÂNCIA DE PESAGEM
            # ==========================================

            tolerancia = 0.01


            op["peso_minimo_g"] = (
                op["peso_liq_g"] *
                (1 - tolerancia)
            )

            op["peso_maximo_g"] = (
                op["peso_liq_g"] *
                (1 + tolerancia)
            )


            # ==========================================
            # ABRE A PÁGINA
            # ==========================================

            return render(
                request,
                "controle_peso.html",
                {
                    "op": op,
                    "total_inspecoes": total_inspecoes,
                    "conformes": conformes,
                    "nao_conformes": nao_conformes,
                }
            )


    # ==========================================================
    # OP NÃO ENCONTRADA
    # ==========================================================

    return render(
        request,
        "controle_peso.html",
        {
            "op": None
        }
    )
    

def chao_fabrica(request):

    dados = consulta_chao_fabrica()

    return render(
        request,
        "relatorios/chao_fabrica.html",
        {
            "dados": dados
        }
    )
    
    
def atualizar_ordem_chao_fabrica(request):

    if request.method != "POST":

        return JsonResponse(
            {
                "sucesso": False,
                "erro": "Método não permitido."
            },
            status=405
        )

    try:

        dados = json.loads(request.body)

        salvar_ordem_chao_fabrica(dados)

        return JsonResponse(
            {
                "sucesso": True
            }
        )

    except Exception as e:

        return JsonResponse(
            {
                "sucesso": False,
                "erro": str(e)
            },
            status=500
        )
        
        
def relatorio_lote_validade(request):

    dados = buscar_lote_validade()

    return render(
    request,
    "relatorios/relatorio_lote_validade.html",
    {
        "dados": dados
    })
    
    
def exportar_lote_validade_excel(request):

    dados = buscar_lote_validade()

    wb = Workbook()
    ws = wb.active
    ws.title = "Lote e Validade"

    # Cabeçalho
    ws.append([
        "Código Produto",
        "Nome Produto",
        "Código Lote",
        "Validade",
        "Estoque",
        "Quantidade Disponível",
        "Quantidade Entrada",
        "Quantidade Reservada",
        "Quantidade Saída",
        "Dias Vencimento"
    ])

    # Dados
    for item in dados:

        ws.append([
            item["codigoProduto"],
            item["NomeProduto"],
            item["CodigoLote"],
            item["Validade"],
            item["LocalEstoque"],
            item["nQuantDisponivel"],
            item["nQuantEntrada"],
            item["nQuantReservada"],
            item["nQuantSaida"],
            item["diasVencimento"],
        ])

    # Ajuste de largura
    larguras = {
        "A": 18,
        "B": 45,
        "C": 25,
        "D": 15,
        "E": 20,
        "F": 22,
        "G": 22,
        "H": 22,
        "I": 20,
        "J": 18,
    }

    for coluna, largura in larguras.items():
        ws.column_dimensions[coluna].width = largura

    # Resposta para download
    response = HttpResponse(
        content_type=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        )
    )

    response["Content-Disposition"] = (
        'attachment; filename="lote_validade.xlsx"'
    )

    wb.save(response)

    return response


def relatorio_classificacao_cliente(request):

    dados = BuscarclassificacaoCliente()

    return render(

        request,

        "relatorios/relatorio_classificacao_cliente.html",

        {

            "dados": dados

        }
    )
    
def exportar_classificacao_cliente_excel(request):

    dados = BuscarclassificacaoCliente()

    df = pd.DataFrame(dados)

    nome_colunas = {
        "identificacao_nCod": "Código Conta",
        "DataRegistro": "Data Registro",
        "CNPJ": "CNPJ",
        "Nome": "Nome",
        "qtd_oportunidades": "Qtd. Oportunidades",
        "UltimaAtividadeCRM": "Última Atividade CRM",
        "qtd_pedidos": "Qtd. Pedidos",
        "UltimaAtividadePedidos": "Última Atividade Pedidos",
        "status_crm": "Status CRM",
        "status_pedido": "Status Pedido",
        "classificacao": "Classificação",
    }

    df = df.rename(columns=nome_colunas)

    resposta = HttpResponse(
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

    resposta["Content-Disposition"] = (
        'attachment; filename="classificacao_clientes.xlsx"'
    )

    with pd.ExcelWriter(resposta, engine="openpyxl") as writer:

        df.to_excel(
            writer,
            index=False,
            sheet_name="Classificação"
        )

    return resposta


def _chave_hostinger():
    chave = hashlib.sha256(
        settings.SECRET_KEY.encode("utf-8")
    ).digest()

    return base64.urlsafe_b64encode(chave)


def criptografar_senha_hostinger(senha):
    fernet = Fernet(_chave_hostinger())

    return fernet.encrypt(
        senha.encode("utf-8")
    ).decode("utf-8")


def descriptografar_senha_hostinger(senha_criptografada):
    fernet = Fernet(_chave_hostinger())

    return fernet.decrypt(
        senha_criptografada.encode("utf-8")
    ).decode("utf-8")



@login_required
def agenda_reunioes(request):

    # ---------------------------------------------------------
    # VERIFICAR CONTA HOSTINGER
    # ---------------------------------------------------------

    try:

        conta = ContaHostinger.objects.get(
            usuario=request.user
        )

    except ContaHostinger.DoesNotExist:

        return redirect("agenda_conectar")


    # ---------------------------------------------------------
    # BUSCAR REUNIÕES DO BANCO
    # ---------------------------------------------------------

    reunioes_db = (
        ReuniaoAgenda.objects
        .filter(conta=conta)
        .order_by("inicio")
    )


    reunioes = []

    for reuniao in reunioes_db:

        reunioes.append({
            "id": reuniao.id,
            
            "uid": reuniao.uid,

            "titulo": reuniao.titulo,

            "inicio": (
                reuniao.inicio.strftime(
                    "%Y%m%dT%H%M%S"
                )
                if reuniao.inicio
                else ""
            ),

            "fim": (
                reuniao.fim.strftime(
                    "%Y%m%dT%H%M%S"
                )
                if reuniao.fim
                else ""
            ),

            "inicio_formatado": (
                reuniao.inicio_formatado
            ),

            "fim_formatado": (
                reuniao.fim_formatado
            ),

            "data": (
                reuniao.data.strftime(
                    "%Y-%m-%d"
                )
                if reuniao.data
                else ""
            ),

            "hora_inicio": reuniao.hora_inicio,

            "hora_fim": reuniao.hora_fim,

            "organizador_nome": (
                reuniao.organizador_nome
            ),

            "organizador_email": (
                reuniao.organizador_email
            ),

            "participantes": [
                {
                    "email": participante.email,
                    "status": participante.get_status_display(),
                }
                for participante in reuniao.respostas_participantes.all()
            ],

            "link_reuniao": (
                reuniao.link_reuniao
            ),

            "local": reuniao.local,

            "status": reuniao.status,

            "descricao": reuniao.descricao,

        })


    # ---------------------------------------------------------
    # CONTEXTO
    # ---------------------------------------------------------

    contexto = {

        "reunioes": reunioes,

        "erro": "",

        "email_usuario": conta.email,

    }


    return render(
        request,
        "agenda/reunioes.html",
        contexto
    )    
    
    
@login_required
def agenda_conectar(request):

    erro = ""

    email_usuario = ""


    # ---------------------------------------------------------
    # SE JÁ EXISTE UMA CONTA
    # NÃO PRECISA CADASTRAR NOVAMENTE
    # ---------------------------------------------------------

    if ContaHostinger.objects.filter(
        usuario=request.user
    ).exists():

        return redirect("agenda_reunioes")


    # ---------------------------------------------------------
    # FORMULÁRIO
    # ---------------------------------------------------------

    if request.method == "POST":

        email_usuario = request.POST.get(
            "email",
            ""
        ).strip()

        senha = request.POST.get(
            "senha",
            ""
        )


        # -----------------------------------------------------
        # VALIDAÇÕES
        # -----------------------------------------------------

        if not email_usuario:

            erro = "Informe o e-mail."

        elif not senha:

            erro = "Informe a senha."

        else:

            # -------------------------------------------------
            # TESTAR CONEXÃO COM HOSTINGER
            # -------------------------------------------------

            resultado = buscar_reunioes(
                email_usuario,
                senha
            )


            if resultado["sucesso"]:

                # ---------------------------------------------
                # SALVAR CONTA
                # ---------------------------------------------

                ContaHostinger.objects.create(

                    usuario=request.user,

                    email=email_usuario,

                    senha_criptografada=(
                        criptografar_senha_hostinger(
                            senha
                        )
                    ),

                )


                # ---------------------------------------------
                # IR PARA O CALENDÁRIO
                # ---------------------------------------------

                return redirect(
                    "agenda_reunioes"
                )


            else:

                erro = resultado["erro"]


    # ---------------------------------------------------------
    # TELA DE CONEXÃO
    # ---------------------------------------------------------

    contexto = {

        "erro": erro,

        "email_usuario": email_usuario,

    }


    return render(
        request,
        "agenda/conectar.html",
        contexto
    )
    
    
@login_required
def sincronizar_agenda(request):

    if request.method == "POST":

        try:
            from .views import descriptografar_senha_hostinger

            conta = ContaHostinger.objects.get(
                usuario=request.user
            )

            senha = descriptografar_senha_hostinger(
                conta.senha_criptografada
            )

            resultado = buscar_reunioes(
                conta.email,
                senha,
                conta=conta
            )

            if not resultado["sucesso"]:

                messages.error(
                    request,
                    resultado["erro"]
                )

        except ContaHostinger.DoesNotExist:

            messages.error(
                request,
                "Nenhuma conta de e-mail cadastrada para este usuário."
            )

        except Exception as e:

            messages.error(
                request,
                f"Erro ao sincronizar agenda: {e}"
            )

    return redirect("agenda_reunioes")

from threading import Thread


@login_required
def sincronizar_todas_agendas_view(request):

    if not request.user.is_staff:
        return redirect("agenda_reunioes")

    if request.method == "POST":

        from .services.hostinger_calendar import (
            sincronizar_todas_agendas
        )

        def executar_sincronizacao():

            try:
                sincronizar_todas_agendas()

            except Exception as e:
                print(
                    f"Erro na sincronização geral: {e}"
                )

        Thread(
            target=executar_sincronizacao,
            daemon=True
        ).start()

    return redirect("agenda_reunioes")



from django.http import JsonResponse
from django.db import connection


def indicadores_comercial_dados(request):

    sql = """
        SELECT *
        FROM ViesanoDW.vw_ia_comercial;
    """

    with connection.cursor() as cursor:

        cursor.execute(sql)

        colunas = [
            coluna[0]
            for coluna in cursor.description
        ]

        registros = [
            dict(
                zip(
                    colunas,
                    linha
                )
            )
            for linha in cursor.fetchall()
        ]


    # =====================================================
    # INDICADORES BÁSICOS
    # =====================================================

    total_oportunidades = len(
        registros
    )


    total_ativos = sum(
        1
        for registro in registros
        if registro["status"] == "Ativo"
    )


    total_conquistados = sum(
    1
    for registro in registros
    if registro["status"] == "Conquistado"
)

    taxa_conversao = (
        (
            total_conquistados
            / total_oportunidades
        ) * 100
        if total_oportunidades > 0
        else 0
    )
    
    
    taxa_conversao = (
    (
        total_conquistados
        / total_oportunidades
        ) * 100
        if total_oportunidades > 0
        else 0
    )


    total_suspensos = sum(
        1
        for registro in registros
        if registro["status"] == "Suspenso"
    )


    total_cancelados = sum(
        1
        for registro in registros
        if registro["status"] == "Cancelado"
    )
    
    
    total_suspensas_canceladas = (
        total_suspensos
        + total_cancelados
    )


    valor_pipeline = sum(
    float(
            registro["valor"] or 0
        )
        for registro in registros
        if registro["status"] == "Ativo"
    )
    
    valor_conquistado = sum(
    float(
        registro["valor"] or 0
    )
    for registro in registros
    if registro["status"] == "Conquistado"
)
    base_absorcao = (
    valor_pipeline
    + valor_conquistado
)

    absorcao_pipeline = (
        (
            valor_conquistado
            / base_absorcao
        ) * 100
        if base_absorcao > 0
        else 0
    )
    


    # =====================================================
    # STATUS
    # =====================================================

    status = {}


    for registro in registros:

        nome = (
            registro["status"]
            or "Sem status"
        )

        status[nome] = (
            status.get(nome, 0)
            + 1
        )


    # =====================================================
    # SOLUÇÃO
    # =====================================================

    solucao = {}


    for registro in registros:

        nome = (
            registro["solucao"]
            or "A definir"
        )

        solucao[nome] = (
            solucao.get(nome, 0)
            + 1
        )


    # =====================================================
    # TEMPERATURA
    # =====================================================

    temperatura = {}


    for registro in registros:

        nome = str(
            registro["temperatura"]
            or 0
        )

        temperatura[nome] = (
            temperatura.get(nome, 0)
            + 1
        )


    # =====================================================
    # EVOLUÇÃO MENSAL
    #
    # BASEADA NA DATA REAL DE INCLUSÃO
    # DA OPORTUNIDADE NO CRM
    # =====================================================

    evolucao_mensal = {}


    for registro in registros:

        data_inclusao = (
            registro["DataInclusao"]
        )


        if not data_inclusao:

            continue


        chave = data_inclusao.strftime(
            "%Y-%m"
        )


        if chave not in evolucao_mensal:

            evolucao_mensal[chave] = {

                "mes": chave,

                "pipeline": 0

            }


        evolucao_mensal[chave][
            "pipeline"
        ] += float(
            registro["valor"] or 0
        )


    evolucao_mensal = sorted(
        evolucao_mensal.values(),
        key=lambda item: item["mes"]
    )
    
    
    # =====================================================
    # FLUXO DE LEADS
    #
    # ENTRADAS = DataInclusao
    # SAÍDAS = DataConclusao
    # =====================================================

    fluxo_leads = {}

    for registro in registros:

        # -----------------------------
        # ENTRADA
        # -----------------------------

        data_entrada = registro.get(
            "DataInclusao"
        )

        if data_entrada:

            chave = data_entrada.strftime(
                "%Y-%m"
            )

            if chave not in fluxo_leads:

                fluxo_leads[chave] = {
                    "mes": chave,
                    "entradas": 0,
                    "saidas": 0
                }

            fluxo_leads[chave]["entradas"] += 1


        # -----------------------------
        # SAÍDA
        # -----------------------------

        data_saida = registro.get(
        "DataConclusao"
        )

        if data_saida:

            if isinstance(data_saida, str):

                data_saida = datetime.strptime(
                    data_saida,
                    "%Y-%m-%d"
                )

            chave = data_saida.strftime(
                "%Y-%m"
            )

            if chave not in fluxo_leads:

                fluxo_leads[chave] = {
                    "mes": chave,
                    "entradas": 0,
                    "saidas": 0
                }

            fluxo_leads[chave]["saidas"] += 1


    fluxo_leads = sorted(
        fluxo_leads.values(),
        key=lambda item: item["mes"]
    )
    
    
     # =====================================================
    # TEMPO MÉDIO DE NEGOCIAÇÃO
    #
    # CONSIDERA APENAS OPORTUNIDADES CONCLUÍDAS
    # =====================================================

    tempos_negociacao = [
        registro["DiasNoPipeline"]
        for registro in registros
        if registro.get("DiasNoPipeline") is not None
        and registro.get("DataConclusao") is not None
    ]

    tempo_medio_negociacao = (
        round(
            sum(tempos_negociacao)
            / len(tempos_negociacao)
        )
        if tempos_negociacao
        else 0
    )
    


    # =====================================================
    # RESPOSTA
    # =====================================================

    return JsonResponse({
        
        "total_oportunidades":
            total_oportunidades,

        "total_ativos":
            total_ativos,

        "total_conquistados":
            total_conquistados,

        "total_suspensos":
            total_suspensos,

        "total_cancelados":
            total_cancelados,

        "valor_pipeline":
            valor_pipeline,

        "status":
            status,

        "solucao":
            solucao,

        "temperatura":
            temperatura,

        "evolucao_mensal":
            evolucao_mensal,
            
        "taxa_conversao":
        taxa_conversao,
        
        "total_suspensas_canceladas":
        total_suspensas_canceladas,
        
        "valor_conquistado": 
        valor_conquistado,
        
        "absorcao_pipeline":
        absorcao_pipeline,
        
        "fluxo_leads":
        fluxo_leads,
        
        "tempo_medio_negociacao":
        tempo_medio_negociacao,

    })
    
    
    

@login_required
def financeiro_dre(request):

    from decimal import Decimal
    from datetime import date
    from django.core.paginator import Paginator

    usuario = request.user

    # ==========================================================
    # CONTROLE DE ACESSO
    # ==========================================================

    if not (
        usuario.is_superuser
        or usuario.email.lower() in [
            "fabio.soares@viesano.com.br",
            "aline.andrade@viesano.com.br",
            "andre.machado@viesano.com.br",
        ]
    ):
        return HttpResponseForbidden(
            "Você não tem permissão para acessar este relatório."
        )

    # ==========================================================
    # DADOS
    # ==========================================================

    dados = buscar_fin_dre()

    # ==========================================================
    # FILTROS
    # ==========================================================

    data_vencimento_inicio = request.GET.get(
        "data_vencimento_inicio", ""
    )

    data_vencimento_fim = request.GET.get(
        "data_vencimento_fim", ""
    )

    data_pagamento_inicio = request.GET.get(
        "data_pagamento_inicio", ""
    )

    data_pagamento_fim = request.GET.get(
        "data_pagamento_fim", ""
    )

    status_filtro = request.GET.get("status", "")
    sla_filtro = request.GET.get("sla", "")
    dre_filtro = request.GET.get("dre", "")

    # ==========================================================
    # FUNÇÕES AUXILIARES
    # ==========================================================

    def valor_decimal(valor):

        if valor is None:
            return Decimal("0")

        try:
            return Decimal(str(valor))
        except (ValueError, TypeError):
            return Decimal("0")

    def dinheiro(valor):

        valor = valor_decimal(valor)

        return (
            f"R$ {valor:,.2f}"
            .replace(",", "X")
            .replace(".", ",")
            .replace("X", ".")
        )

    # ==========================================================
    # APLICAÇÃO DOS FILTROS
    # ==========================================================

    dados_filtrados = []

    for item in dados:

        status = item.get("cStatus")
        status_sla = item.get("StatusPagamento")

        # ======================================================
        # TIPO
        # ======================================================

        if status == "RECEBIDO":
            tipo = "ENTRADA"
        else:
            tipo = "DESPESA"

        item["Tipo"] = tipo

        # ======================================================
        # DATAS
        # ======================================================

        data_vencimento = item.get("dDtPrevisao")
        data_pagamento = item.get("dDtPagamento")

        # ======================================================
        # PRAZO
        # ======================================================

        prazo = None

        if (
            status == "PAGO"
            and data_vencimento
            and data_pagamento
        ):
            prazo = (
                data_vencimento - data_pagamento
            ).days

        elif (
            status == "A VENCER"
            and data_vencimento
        ):
            prazo = (
                data_vencimento - date.today()
            ).days

        item["Prazo"] = prazo

        # ======================================================
        # FILTRO STATUS
        # ======================================================

        if status_filtro:

            if status != status_filtro:
                continue

        # ======================================================
        # FILTRO SLA
        # ======================================================

        if sla_filtro:

            if status_sla != sla_filtro:
                continue

        # ======================================================
        # FILTRO DRE
        # ======================================================

        if dre_filtro:

            if item.get("descricaoDRE") != dre_filtro:
                continue

        # ======================================================
        # FILTRO VENCIMENTO
        # ======================================================

        if data_vencimento_inicio:

            if not data_vencimento:
                continue

            if str(data_vencimento) < data_vencimento_inicio:
                continue

        if data_vencimento_fim:

            if not data_vencimento:
                continue

            if str(data_vencimento) > data_vencimento_fim:
                continue

        # ======================================================
        # FILTRO PAGAMENTO
        # ======================================================

        if data_pagamento_inicio:

            if not data_pagamento:
                continue

            if str(data_pagamento) < data_pagamento_inicio:
                continue

        if data_pagamento_fim:

            if not data_pagamento:
                continue

            if str(data_pagamento) > data_pagamento_fim:
                continue

        # ======================================================
        # VALORES FORMATADOS
        # ======================================================

        item["valor_titulo_formatado"] = dinheiro(
            item.get("nValorTitulo")
        )

        item["valor_pago_formatado"] = dinheiro(
            item.get("nValPago")
        )

        # ======================================================
        # ADICIONA AOS DADOS FILTRADOS
        # ======================================================

        dados_filtrados.append(item)

    # ==========================================================
    # TOTAIS
    # ==========================================================

    # ----------------------------------------------------------
    # DESPESAS
    # ----------------------------------------------------------

    total_despesas = sum(
        (
            valor_decimal(item.get("nValorTitulo"))
            for item in dados_filtrados
            if item.get("Tipo") == "DESPESA"
        ),
        Decimal("0")
    )

    # ----------------------------------------------------------
    # ENTRADAS
    # ----------------------------------------------------------

    total_entradas = sum(
        (
            valor_decimal(item.get("nValorTitulo"))
            for item in dados_filtrados
            if item.get("Tipo") == "ENTRADA"
        ),
        Decimal("0")
    )

    # ----------------------------------------------------------
    # LUCRO BRUTO
    # ----------------------------------------------------------

    total_lucro_bruto = sum(
        (
            valor_decimal(item.get("nValorTitulo"))
            for item in dados_filtrados
        ),
        Decimal("0")
    )

    # ----------------------------------------------------------
    # RECEBIDO
    # ----------------------------------------------------------

    total_recebido = sum(
        (
            valor_decimal(item.get("nValPago"))
            for item in dados_filtrados
            if item.get("cStatus") == "RECEBIDO"
        ),
        Decimal("0")
    )

    # ----------------------------------------------------------
    # PAGO
    # ----------------------------------------------------------

    total_pago = sum(
        (
            valor_decimal(item.get("nValPago"))
            for item in dados_filtrados
            if item.get("cStatus") == "PAGO"
        ),
        Decimal("0")
    )

    # ----------------------------------------------------------
    # A VENCER
    # ----------------------------------------------------------

    total_a_vencer = sum(
        (
            valor_decimal(item.get("nValorTitulo"))
            for item in dados_filtrados
            if item.get("cStatus") == "A VENCER"
        ),
        Decimal("0")
    )

    # ----------------------------------------------------------
    # DENTRO DO PRAZO
    # ----------------------------------------------------------

    total_dentro_prazo = sum(
        (
            valor_decimal(item.get("nValorTitulo"))
            for item in dados_filtrados
            if item.get("StatusPagamento") == "Dentro do Prazo"
        ),
        Decimal("0")
    )

    # ----------------------------------------------------------
    # FORA DO PRAZO
    # ----------------------------------------------------------

    total_fora_prazo = sum(
        (
            valor_decimal(item.get("nValorTitulo"))
            for item in dados_filtrados
            if item.get("StatusPagamento") == "Fora do Prazo"
        ),
        Decimal("0")
    )

    # ==========================================================
    # INDICADOR DE PONTUALIDADE
    # ==========================================================

    pagamentos_realizados = sum(
        1
        for item in dados_filtrados
        if item.get("cStatus") == "PAGO"
    )

    pagamentos_dentro_prazo = sum(
        1
        for item in dados_filtrados
        if (
            item.get("cStatus") == "PAGO"
            and item.get("StatusPagamento") == "Dentro do Prazo"
        )
    )

    pagamentos_fora_prazo = sum(
        1
        for item in dados_filtrados
        if (
            item.get("cStatus") == "PAGO"
            and item.get("StatusPagamento") == "Fora do Prazo"
        )
    )

    if pagamentos_realizados > 0:

        percentual_pontualidade = (
            pagamentos_dentro_prazo
            / pagamentos_realizados
        ) * 100

    else:

        percentual_pontualidade = Decimal("0")

    percentual_pontualidade_formatado = (
        f"{percentual_pontualidade:.2f}".replace(".", ",")
        + "%"
    )

    # ==========================================================
    # CARDS DINÂMICOS
    # ==========================================================

    if dre_filtro == "Lucro Bruto":

        titulo_card_1 = "TOTAL LUCRO BRUTO"
        valor_card_1 = dinheiro(total_lucro_bruto)

        titulo_card_2 = "TOTAL RECEBIDO"
        valor_card_2 = dinheiro(total_recebido)

        titulo_card_3 = "A RECEBER"
        valor_card_3 = dinheiro(total_a_vencer)

    elif dre_filtro == "Despesas":

        titulo_card_1 = "TOTAL DESPESAS"
        valor_card_1 = dinheiro(total_despesas)

        titulo_card_2 = "TOTAL PAGO"
        valor_card_2 = dinheiro(total_pago)

        titulo_card_3 = "A VENCER"
        valor_card_3 = dinheiro(total_a_vencer)

    else:

        titulo_card_1 = "TOTAL DESPESAS"
        valor_card_1 = dinheiro(total_despesas)

        titulo_card_2 = "TOTAL ENTRADAS"
        valor_card_2 = dinheiro(total_entradas)

        titulo_card_3 = "TOTAL PAGO"
        valor_card_3 = dinheiro(total_pago)

    # ==========================================================
    # PAGINAÇÃO
    # ==========================================================

    paginator = Paginator(
        dados_filtrados,
        25
    )

    pagina_numero = request.GET.get("page")

    pagina = paginator.get_page(
        pagina_numero
    )

    # ==========================================================
    # QUERY STRING
    # Mantém os filtros quando troca de página
    # ==========================================================

    parametros = request.GET.copy()

    parametros.pop("page", None)

    query_string = parametros.urlencode()

    # ==========================================================
    # CONTEXTO
    # ==========================================================

    contexto = {

        # Dados da página atual
        "dados": pagina,

        # Total de registros após todos os filtros
        "dados_total": len(dados_filtrados),

        # Objeto de paginação
        "pagina": pagina,

        # Mantém os filtros na paginação
        "query_string": query_string,

        # ------------------------------------------------------
        # Filtros
        # ------------------------------------------------------

        "data_vencimento_inicio": data_vencimento_inicio,
        "data_vencimento_fim": data_vencimento_fim,

        "data_pagamento_inicio": data_pagamento_inicio,
        "data_pagamento_fim": data_pagamento_fim,

        "status_filtro": status_filtro,
        "sla_filtro": sla_filtro,
        "dre_filtro": dre_filtro,

        # ------------------------------------------------------
        # Cards dinâmicos
        # ------------------------------------------------------

        "titulo_card_1": titulo_card_1,
        "valor_card_1": valor_card_1,

        "titulo_card_2": titulo_card_2,
        "valor_card_2": valor_card_2,

        "titulo_card_3": titulo_card_3,
        "valor_card_3": valor_card_3,

        # ------------------------------------------------------
        # Totais
        # ------------------------------------------------------

        "total_despesas": dinheiro(total_despesas),
        "total_entradas": dinheiro(total_entradas),
        "total_pago": dinheiro(total_pago),
        "total_a_vencer": dinheiro(total_a_vencer),
        "total_dentro_prazo": dinheiro(total_dentro_prazo),
        "total_fora_prazo": dinheiro(total_fora_prazo),

        # ------------------------------------------------------
        # Indicador de pontualidade
        # ------------------------------------------------------

        "pagamentos_realizados": pagamentos_realizados,
        "pagamentos_dentro_prazo": pagamentos_dentro_prazo,
        "pagamentos_fora_prazo": pagamentos_fora_prazo,

        "percentual_pontualidade": (
            percentual_pontualidade_formatado
        ),
    }

    # ==========================================================
    # RENDER
    # ==========================================================

    return render(
        request,
        "relatorios/financeiro_dre.html",
        contexto
    )
    
    
    
@login_required
def exportar_financeiro_dre(request):

    from decimal import Decimal
    from datetime import date

    from django.http import HttpResponse

    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment


    # ==========================================================
    # CONTROLE DE ACESSO
    # ==========================================================

    usuario = request.user

    if not (
        usuario.is_superuser
        or usuario.email.lower() in [
            "fabio.soares@viesano.com.br",
            "aline.andrade@viesano.com.br",
            "andre.machado@viesano.com.br",
        ]
    ):
        return HttpResponse(
            "Você não tem permissão para exportar este relatório.",
            status=403
        )


    # ==========================================================
    # DADOS
    # ==========================================================

    dados = buscar_fin_dre()


    # ==========================================================
    # FILTROS
    # ==========================================================

    data_vencimento_inicio = request.GET.get(
        "data_vencimento_inicio",
        ""
    )

    data_vencimento_fim = request.GET.get(
        "data_vencimento_fim",
        ""
    )

    data_pagamento_inicio = request.GET.get(
        "data_pagamento_inicio",
        ""
    )

    data_pagamento_fim = request.GET.get(
        "data_pagamento_fim",
        ""
    )

    status_filtro = request.GET.get(
        "status",
        ""
    )

    sla_filtro = request.GET.get(
        "sla",
        ""
    )

    # NOVO: FILTRO DRE
    dre_filtro = request.GET.get(
        "dre",
        ""
    )


    # ==========================================================
    # FUNÇÃO PARA VALORES
    # ==========================================================

    def valor_decimal(valor):

        if valor is None:
            return Decimal("0")

        try:
            return Decimal(str(valor))

        except:
            return Decimal("0")


    # ==========================================================
    # PROCESSAMENTO E FILTROS
    # ==========================================================

    dados_filtrados = []


    for item in dados:

        status = item.get("cStatus")

        status_sla = item.get("StatusPagamento")

        data_vencimento = item.get("dDtPrevisao")

        data_pagamento = item.get("dDtPagamento")


        # ======================================================
        # PRAZO
        # ======================================================

        prazo = None


        if (
            status == "PAGO"
            and data_vencimento
            and data_pagamento
        ):

            prazo = (
                data_vencimento - data_pagamento
            ).days


        elif (
            status == "A VENCER"
            and data_vencimento
        ):

            prazo = (
                data_vencimento - date.today()
            ).days


        item["Prazo"] = prazo


        # ======================================================
        # FILTRO STATUS
        # ======================================================

        if status_filtro:

            if status != status_filtro:
                continue


        # ======================================================
        # FILTRO SLA
        # ======================================================

        if sla_filtro:

            if status_sla != sla_filtro:
                continue


        # ======================================================
        # FILTRO DRE
        # ======================================================

        if dre_filtro:

            if item.get("descricaoDRE") != dre_filtro:
                continue


        # ======================================================
        # FILTRO VENCIMENTO - INÍCIO
        # ======================================================

        if data_vencimento_inicio:

            if not data_vencimento:
                continue

            if str(data_vencimento) < data_vencimento_inicio:
                continue


        # ======================================================
        # FILTRO VENCIMENTO - FIM
        # ======================================================

        if data_vencimento_fim:

            if not data_vencimento:
                continue

            if str(data_vencimento) > data_vencimento_fim:
                continue


        # ======================================================
        # FILTRO PAGAMENTO - INÍCIO
        # ======================================================

        if data_pagamento_inicio:

            if not data_pagamento:
                continue

            if str(data_pagamento) < data_pagamento_inicio:
                continue


        # ======================================================
        # FILTRO PAGAMENTO - FIM
        # ======================================================

        if data_pagamento_fim:

            if not data_pagamento:
                continue

            if str(data_pagamento) > data_pagamento_fim:
                continue


        # ======================================================
        # ADICIONA
        # ======================================================

        dados_filtrados.append(item)


    # ==========================================================
    # CRIA EXCEL
    # ==========================================================

    wb = Workbook()

    ws = wb.active

    ws.title = "Financeiro"


    # ==========================================================
    # CABEÇALHO
    # ==========================================================

    cabecalho = [

        "DRE",

        "Categoria",

        "Emissão",

        "Vencimento",

        "Pagamento",

        "Cliente / Fornecedor",

        "Valor Título",

        "Valor Pago",

        "Status",

        "Prazo",

        "SLA",

    ]

    ws.append(cabecalho)


    # ==========================================================
    # ESTILO CABEÇALHO
    # ==========================================================

    for cell in ws[1]:

        cell.font = Font(
            bold=True,
            color="FFFFFF"
        )

        cell.fill = PatternFill(
            "solid",
            fgColor="174F35"
        )

        cell.alignment = Alignment(
            horizontal="center"
        )


    # ==========================================================
    # DADOS
    # ==========================================================

    for item in dados_filtrados:

        ws.append([

            item.get("descricaoDRE") or "-",

            item.get("descricao") or "-",

            item.get("dDtEmissao"),

            item.get("dDtPrevisao"),

            item.get("dDtPagamento"),

            item.get("razao_social") or "-",

            valor_decimal(
                item.get("nValorTitulo")
            ),

            valor_decimal(
                item.get("nValPago")
            ),

            item.get("cStatus") or "-",

            item.get("Prazo"),

            item.get("StatusPagamento") or "-",

        ])


    # ==========================================================
    # FORMATAÇÃO
    # ==========================================================

    for row in ws.iter_rows(
        min_row=2,
        max_row=ws.max_row
    ):

        # ------------------------------------------------------
        # DATAS
        # ------------------------------------------------------

        for coluna in [3, 4, 5]:

            cell = row[coluna - 1]

            if cell.value:

                cell.number_format = "DD/MM/YYYY"


        # ------------------------------------------------------
        # VALORES
        # ------------------------------------------------------

        for coluna in [7, 8]:

            cell = row[coluna - 1]

            cell.number_format = 'R$ #,##0.00'


    # ==========================================================
    # FILTRO AUTOMÁTICO
    # ==========================================================

    if ws.max_row > 1:

        ws.auto_filter.ref = ws.dimensions


    # ==========================================================
    # CONGELAR CABEÇALHO
    # ==========================================================

    ws.freeze_panes = "A2"


    # ==========================================================
    # LARGURA DAS COLUNAS
    # ==========================================================

    larguras = {

        "A": 25,

        "B": 30,

        "C": 13,

        "D": 13,

        "E": 13,

        "F": 35,

        "G": 18,

        "H": 18,

        "I": 15,

        "J": 12,

        "K": 20,

    }


    for coluna, largura in larguras.items():

        ws.column_dimensions[
            coluna
        ].width = largura


    # ==========================================================
    # RESPOSTA
    # ==========================================================

    response = HttpResponse(

        content_type=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        )

    )

    response["Content-Disposition"] = (
        'attachment; filename="financeiro_dre.xlsx"'
    )


    wb.save(response)


    return response

    
    
from collections import defaultdict
from datetime import date, datetime
from django.http import JsonResponse, HttpResponseForbidden


def indicadores_financeiro_dados(request):

    # =========================================================
    # ACESSO
    # =========================================================

    if not request.user.is_authenticated:
        return HttpResponseForbidden(
            "Você precisa estar logado para acessar este relatório."
        )

    email_usuario = (
        request.user.email or ""
    ).lower().strip()

    emails_permitidos = [
        "fabio.soares@viesano.com.br",
        "aline.andrade@viesano.com.br",
        "andre.machado@viesano.com.br",
    ]

    if not (
        request.user.is_superuser
        or email_usuario in emails_permitidos
    ):
        return HttpResponseForbidden(
            "Você não possui permissão para acessar este relatório."
        )

    # =========================================================
    # DADOS
    # =========================================================

    dados = buscar_fin_dre()

    # =========================================================
    # FILTROS
    # =========================================================

    data_vencimento_inicio = request.GET.get(
        "data_vencimento_inicio"
    )

    data_vencimento_fim = request.GET.get(
        "data_vencimento_fim"
    )

    data_pagamento_inicio = request.GET.get(
        "data_pagamento_inicio"
    )

    data_pagamento_fim = request.GET.get(
        "data_pagamento_fim"
    )

    filtro_status = request.GET.get(
        "status"
    )

    filtro_sla = request.GET.get(
        "sla"
    )

    # =========================================================
    # CONVERSÃO DAS DATAS
    # =========================================================

    def converter_data(valor):

        if not valor:
            return None

        try:

            return datetime.strptime(
                valor,
                "%Y-%m-%d"
            ).date()

        except Exception:

            return None

    vencimento_inicio = converter_data(
        data_vencimento_inicio
    )

    vencimento_fim = converter_data(
        data_vencimento_fim
    )

    pagamento_inicio = converter_data(
        data_pagamento_inicio
    )

    pagamento_fim = converter_data(
        data_pagamento_fim
    )

    # =========================================================
    # FILTRAGEM
    # =========================================================

    filtrados = []

    for item in dados:

        data_vencimento = item.get(
            "dDtPrevisao"
        )

        data_pagamento = item.get(
            "dDtPagamento"
        )

        status = str(
            item.get("cStatus") or ""
        ).strip().upper()

        # -----------------------------------------------------
        # FILTRO VENCIMENTO
        # -----------------------------------------------------

        if (
            vencimento_inicio
            and (
                not data_vencimento
                or data_vencimento < vencimento_inicio
            )
        ):
            continue

        if (
            vencimento_fim
            and (
                not data_vencimento
                or data_vencimento > vencimento_fim
            )
        ):
            continue

        # -----------------------------------------------------
        # FILTRO PAGAMENTO
        # -----------------------------------------------------

        if pagamento_inicio:

            if (
                not data_pagamento
                or data_pagamento < pagamento_inicio
            ):
                continue

        if pagamento_fim:

            if (
                not data_pagamento
                or data_pagamento > pagamento_fim
            ):
                continue

        # -----------------------------------------------------
        # FILTRO STATUS
        # -----------------------------------------------------

        if filtro_status:

            if status != filtro_status.upper():
                continue

        # -----------------------------------------------------
        # SLA
        # -----------------------------------------------------

        status_pagamento = (
            item.get("StatusPagamento")
            or "Sem Validação"
        )

        if filtro_sla:

            if status_pagamento != filtro_sla:
                continue

        # -----------------------------------------------------
        # PRAZO
        # -----------------------------------------------------

        prazo = None

        if status == "PAGO":

            if (
                data_vencimento
                and data_pagamento
            ):

                prazo = (
                    data_vencimento
                    - data_pagamento
                ).days

        elif status == "A VENCER":

            if data_vencimento:

                prazo = (
                    data_vencimento
                    - date.today()
                ).days

        item["Prazo"] = prazo

        filtrados.append(
            item
        )

    # =========================================================
    # TOTAL PAGO
    #
    # Somente o valor efetivamente pago.
    # =========================================================

    total_pago = sum(

        float(
            item.get("nValPago") or 0
        )

        for item in filtrados

        if str(
            item.get("cStatus") or ""
        ).strip().upper() == "PAGO"

    )

    # =========================================================
    # A VENCER
    #
    # Como ainda não existe pagamento,
    # usamos o valor do título.
    # =========================================================

    total_a_vencer = sum(

        float(
            item.get("nValorTitulo") or 0
        )

        for item in filtrados

        if str(
            item.get("cStatus") or ""
        ).strip().upper() == "A VENCER"

    )

    # =========================================================
    # TOTAL FINANCEIRO
    #
    # Pago + A Vencer
    #
    # ATRASADO não entra.
    # =========================================================

    total_despesas = (
        total_pago
        + total_a_vencer
    )

    # =========================================================
    # DENTRO DO PRAZO
    #
    # Somente PAGO.
    # Usa o valor efetivamente pago.
    # =========================================================

    total_dentro_prazo = sum(

        float(
            item.get("nValPago") or 0
        )

        for item in filtrados

        if (

            str(
                item.get("cStatus") or ""
            ).strip().upper() == "PAGO"

            and

            item.get("StatusPagamento")
            == "Dentro do Prazo"

        )

    )

    # =========================================================
    # FORA DO PRAZO
    #
    # Somente PAGO.
    # Usa o valor efetivamente pago.
    # =========================================================

    total_fora_prazo = sum(

        float(
            item.get("nValPago") or 0
        )

        for item in filtrados

        if (

            str(
                item.get("cStatus") or ""
            ).strip().upper() == "PAGO"

            and

            item.get("StatusPagamento")
            == "Fora do Prazo"

        )

    )

    # =========================================================
    # PAGAMENTOS REALIZADOS
    # =========================================================

    pagamentos_realizados = sum(

        1

        for item in filtrados

        if str(
            item.get("cStatus") or ""
        ).strip().upper() == "PAGO"

    )

    # =========================================================
    # PAGAMENTOS DENTRO DO PRAZO
    # =========================================================

    pagamentos_dentro_prazo = sum(

        1

        for item in filtrados

        if (

            str(
                item.get("cStatus") or ""
            ).strip().upper() == "PAGO"

            and

            item.get("StatusPagamento")
            == "Dentro do Prazo"

        )

    )

    # =========================================================
    # PAGAMENTOS FORA DO PRAZO
    # =========================================================

    pagamentos_fora_prazo = sum(

        1

        for item in filtrados

        if (

            str(
                item.get("cStatus") or ""
            ).strip().upper() == "PAGO"

            and

            item.get("StatusPagamento")
            == "Fora do Prazo"

        )

    )

    # =========================================================
    # PONTUALIDADE
    # =========================================================

    percentual_pontualidade = 0

    if pagamentos_realizados > 0:

        percentual_pontualidade = (

            pagamentos_dentro_prazo
            /
            pagamentos_realizados

        ) * 100

    # =========================================================
    # CURVA 80/20
    #
    # SOMENTE PAGAMENTOS REALIZADOS
    # Usa nValPago.
    # =========================================================

    categorias = defaultdict(float)

    for item in filtrados:

        status_item = str(
            item.get("cStatus") or ""
        ).strip().upper()

        if status_item != "PAGO":
            continue

        categoria = (
            item.get("descricao")
            or "Sem Categoria"
        )

        categorias[categoria] += float(
            item.get("nValPago") or 0
        )

    categorias_ordenadas = sorted(

        categorias.items(),

        key=lambda x: x[1],

        reverse=True

    )

    pareto = []

    acumulado_valor = 0

    for categoria, valor in categorias_ordenadas:

        acumulado_valor += valor

        percentual = (

            (valor / total_pago) * 100

            if total_pago > 0

            else 0

        )

        acumulado = (

            (acumulado_valor / total_pago) * 100

            if total_pago > 0

            else 0

        )

        pareto.append({

            "categoria": categoria,

            "valor": round(
                valor,
                2
            ),

            "percentual": round(
                percentual,
                2
            ),

            "acumulado": round(
                acumulado,
                2
            )

        })

    # =========================================================
    # TOP 5 FORNECEDORES
    #
    # SOMENTE PAGAMENTOS REALIZADOS
    # Usa nValPago.
    # =========================================================

    fornecedores = defaultdict(float)

    for item in filtrados:

        status_item = str(
            item.get("cStatus") or ""
        ).strip().upper()

        if status_item != "PAGO":
            continue

        fornecedor = (
            item.get("razao_social")
            or "Sem Fornecedor"
        )

        fornecedores[fornecedor] += float(
            item.get("nValPago") or 0
        )

    fornecedores_ordenados = sorted(

        fornecedores.items(),

        key=lambda x: x[1],

        reverse=True

    )[:5]

    top5_fornecedores = {

        "labels": [

            fornecedor

            for fornecedor, valor

            in fornecedores_ordenados

        ],

        "values": [

            round(
                valor,
                2
            )

            for fornecedor, valor

            in fornecedores_ordenados

        ]

    }

    # =========================================================
    # STATUS
    #
    # SOMENTE:
    # PAGO
    # A VENCER
    #
    # PAGO     = nValPago
    # A VENCER = nValorTitulo
    # =========================================================

    status = defaultdict(float)

    for item in filtrados:

        situacao = str(
            item.get("cStatus") or ""
        ).strip().upper()

        if situacao == "PAGO":

            status["PAGO"] += float(
                item.get("nValPago") or 0
            )

        elif situacao == "A VENCER":

            status["A VENCER"] += float(
                item.get("nValorTitulo") or 0
            )

    # =========================================================
    # SLA
    #
    # SOMENTE PAGAMENTOS REALIZADOS
    #
    # Dentro do Prazo = nValPago
    # Fora do Prazo   = nValPago
    # =========================================================

    sla = defaultdict(float)

    for item in filtrados:

        status_item = str(
            item.get("cStatus") or ""
        ).strip().upper()

        if status_item != "PAGO":
            continue

        status_sla = (
            item.get("StatusPagamento")
            or "Sem Validação"
        )

        if status_sla == "Dentro do Prazo":

            sla["Dentro do Prazo"] += float(
                item.get("nValPago") or 0
            )

        elif status_sla == "Fora do Prazo":

            sla["Fora do Prazo"] += float(
                item.get("nValPago") or 0
            )

    # =========================================================
    # EVOLUÇÃO DOS PAGAMENTOS
    #
    # REALIZADO:
    # dDtPagamento + nValPago
    #
    # PREVISÃO:
    # dDtPrevisao + nValorTitulo
    # somente A VENCER
    # =========================================================

    pagamentos_por_mes = defaultdict(float)

    previsao_por_mes = defaultdict(float)

    for item in filtrados:

        status_item = str(
            item.get("cStatus") or ""
        ).strip().upper()

        # -----------------------------------------------------
        # PAGAMENTOS REALIZADOS
        # -----------------------------------------------------

        if (

            status_item == "PAGO"

            and

            item.get("dDtPagamento")

        ):

            data_pagamento = item[
                "dDtPagamento"
            ]

            mes = data_pagamento.strftime(
                "%Y-%m"
            )

            pagamentos_por_mes[mes] += float(
                item.get("nValPago") or 0
            )

        # -----------------------------------------------------
        # PREVISÃO
        # -----------------------------------------------------

        elif (

            status_item == "A VENCER"

            and

            item.get("dDtPrevisao")

        ):

            data_vencimento = item[
                "dDtPrevisao"
            ]

            mes = data_vencimento.strftime(
                "%Y-%m"
            )

            previsao_por_mes[mes] += float(
                item.get("nValorTitulo") or 0
            )

    # =========================================================
    # MESES
    # =========================================================

    todos_os_meses = sorted(

        set(

            list(
                pagamentos_por_mes.keys()
            )

            +

            list(
                previsao_por_mes.keys()
            )

        )

    )

    nomes_meses = [

        "Jan",
        "Fev",
        "Mar",
        "Abr",
        "Mai",
        "Jun",
        "Jul",
        "Ago",
        "Set",
        "Out",
        "Nov",
        "Dez"

    ]

    labels = []

    for mes in todos_os_meses:

        ano, numero_mes = mes.split("-")

        numero_mes = int(
            numero_mes
        )

        labels.append(

            f"{nomes_meses[numero_mes - 1]}/{ano}"

        )

    pago = [

        round(

            pagamentos_por_mes.get(
                mes,
                0
            ),

            2

        )

        for mes in todos_os_meses

    ]

    previsao = [

        round(

            previsao_por_mes.get(
                mes,
                0
            ),

            2

        )

        for mes in todos_os_meses

    ]

    evolucao = {

        "labels": labels,

        "pago": pago,

        "previsao": previsao

    }

    # =========================================================
    # JSON
    # =========================================================

    return JsonResponse({

        "total_despesas": round(
            total_despesas,
            2
        ),

        "total_pago": round(
            total_pago,
            2
        ),

        "total_a_vencer": round(
            total_a_vencer,
            2
        ),

        "total_dentro_prazo": round(
            total_dentro_prazo,
            2
        ),

        "total_fora_prazo": round(
            total_fora_prazo,
            2
        ),

        "pagamentos_realizados":
            pagamentos_realizados,

        "pagamentos_dentro_prazo":
            pagamentos_dentro_prazo,

        "pagamentos_fora_prazo":
            pagamentos_fora_prazo,

        "percentual_pontualidade":
            round(
                percentual_pontualidade,
                2
            ),

        "pareto":
            pareto,

        "top5_fornecedores":
            top5_fornecedores,

        "status":
            dict(status),

        "sla":
            dict(sla),

        "evolucao":
            evolucao

    })
    
def monitor_carga_view(request):

    dados = consultar_monitor_carga()
    acessos = consultar_acessos_portal()

    return render(
        request,
        "relatorios/monitor_carga.html",
        {
            "dados": dados,
            "acessos": acessos,
        }
    )
    

from django.views.decorators.clickjacking import xframe_options_sameorigin
@xframe_options_sameorigin
def pedidos_view(request):

    dados = consultar_pedidos()

    return render(
        request,
        "indicadores/comercial/pedidos.html",
        {
            "dados": dados,
        }
    )


def relatorio_aprovacao_mp_qualidade(request):
    dados = BuscarAprovacaoMPQualidade()

    return render(
        request,
        "relatorios/relatorio_aprovacao_mp_qualidade.html",
        {
            "dados": dados
        }
    )
    
    
def exportar_aprovacao_mp_qualidade(request):

    dados = BuscarAprovacaoMPQualidade()

    wb = Workbook()
    ws = wb.active
    ws.title = "Aprovação MP"

    cabecalhos = [
        "ID",
        "Fornecedor",
        "Código Produto",
        "Produto",
        "Quantidade",
        "Lote",
        "Fabricação",
        "Validade",
        "Recebimento",
        "Inspeção",
        "Parecer",
        "Motivo",
        "Observações",
        "Responsável",
    ]

    ws.append(cabecalhos)

    for celula in ws[1]:
        celula.font = Font(bold=True, color="FFFFFF")
        celula.fill = PatternFill(
            "solid",
            fgColor="0D3B66"
        )
        celula.alignment = Alignment(
            horizontal="center"
        )

    for item in dados:

        ws.append([
            item["id"],
            item["codigo_for"],
            item["codigo_produto"],
            item["Produto"],
            item["qtdd"],
            item["lote"],
            item["data_fabricacao"],
            item["data_validade"],
            item["data_recebimento"],
            item["data"],
            item["descricao"],
            item["motivo"],
            item["observacoes"],
            item["nome"],
        ])

    # Formatação das datas
    for row in ws.iter_rows(
        min_row=2,
        min_col=7,
        max_col=10
    ):
        for celula in row:
            celula.number_format = "DD/MM/YYYY"

    # Filtro no Excel
    ws.auto_filter.ref = ws.dimensions

    # Congelar cabeçalho
    ws.freeze_panes = "A2"

    # Ajustar largura das colunas
    for coluna in ws.columns:

        maior = 0
        letra = get_column_letter(
            coluna[0].column
        )

        for celula in coluna:

            if celula.value is not None:

                tamanho = len(
                    str(celula.value)
                )

                if tamanho > maior:
                    maior = tamanho

        ws.column_dimensions[letra].width = min(
            maior + 2,
            40
        )

    response = HttpResponse(
        content_type=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        )
    )

    response["Content-Disposition"] = (
        'attachment; filename="aprovacao_mp_qualidade.xlsx"'
    )

    wb.save(response)

    return response


def visualizar_aprovacao_mp_qualidade(request, id_inspecao):

    ficha = BuscarCabecalhoAprovacaoMPQualidade(id_inspecao)

    dados = BuscarDetalhesInspecao(id_inspecao)

    resultados = {
        item["id_parametro"]: item
        for item in dados
    }

    return render(
        request,
        "relatorios/visualizar_aprovacao_mp_qualidade.html",
        {
            "ficha": ficha,
            "resultados": resultados,
        }
    )

from django.views.decorators.csrf import csrf_exempt
    
@csrf_exempt
def receber_login_destaque(request):

    if request.method != "POST":
        return HttpResponse(status=405)

    token_recebido = request.headers.get("Authorization")
    token_esperado = os.getenv("LOGIN_DESTAQUE_TOKEN")

    if token_recebido != f"Bearer {token_esperado}":
        return HttpResponse(status=403)

    imagem = request.FILES.get("imagem")

    if not imagem:
        return HttpResponse(status=400)

    caminho = (
        settings.BASE_DIR
        / "pedidos"
        / "static"
        / "img"
        / "login_destaque.png"
    )

    with open(caminho, "wb") as destino:
        for chunk in imagem.chunks():
            destino.write(chunk)

    return HttpResponse(status=200)


def agente_comercial_view(request):
    return render(
        request,
        "agente/comercial.html"
    )

from django.views.decorators.http import require_POST
@require_POST
def agente_comercial_chat(request):
    try:
        dados = json.loads(request.body)

        mensagem = dados.get("mensagem", "").strip()

        if not mensagem:
            return JsonResponse(
                {
                    "sucesso": False,
                    "erro": "Digite uma mensagem."
                },
                status=400
            )

        resposta = agente_comercial(mensagem)

        return JsonResponse({
            "sucesso": True,
            "resposta": resposta
        })

    except Exception as e:

        print("ERRO AGENTE COMERCIAL:", e)

        return JsonResponse(
            {
                "sucesso": False,
                "erro": "Não foi possível consultar o agente comercial."
            },
            status=500
        )
        
        
def relatorio_estrutura(request):
    dados = buscarEstruturaProduto()

    return render(
        request,
        "relatorios/relatorio_estrutura_produto.html",
        {
            "dados": dados
        }
    )
    
    
def exportar_estrutura_produto_excel(request):

    produto = request.GET.get("produto")

    query = """
        SELECT
            codigo_produto,
            descricao_produto,
            codigo_item,
            descricao_item,
            quantidade,
            percentual_perda,
            unidade,
            tipo_item
        FROM ViesanoDW.vw_estrutura_produto
    """

    params = []

    if produto:
        query += " WHERE codigo_produto = %s"
        params.append(produto)

    query += """
        ORDER BY codigo_produto, codigo_item
    """

    df = pd.read_sql(
        query,
        connection,
        params=params
    )

    response = HttpResponse(
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

    response["Content-Disposition"] = (
        'attachment; filename="estrutura_produtos.xlsx"'
    )

    df.to_excel(
        response,
        index=False,
        sheet_name="Estrutura Produtos"
    )

    return response


import uuid
@login_required
def criar_reuniao(request):

    if request.method != "POST":
        return redirect("agenda_reunioes")

    try:
        conta = ContaHostinger.objects.get(
            usuario=request.user
        )

        titulo = request.POST.get("titulo", "").strip()
        data = request.POST.get("data", "")
        hora_inicio = request.POST.get("hora_inicio", "")
        hora_fim = request.POST.get("hora_fim", "")
        emails = request.POST.get("participantes", "")
        descricao = request.POST.get("descricao", "")

        if not all([titulo, data, hora_inicio, hora_fim]):
            messages.error(
                request,
                "Preencha título, data e horários."
            )
            return redirect("agenda_reunioes")

        inicio = timezone.make_aware(
            datetime.strptime(
                f"{data} {hora_inicio}",
                "%Y-%m-%d %H:%M"
            )
        )

        fim = timezone.make_aware(
            datetime.strptime(
                f"{data} {hora_fim}",
                "%Y-%m-%d %H:%M"
            )
        )

        if fim <= inicio:
            messages.error(
                request,
                "O horário final deve ser posterior ao inicial."
            )
            return redirect("agenda_reunioes")

        email_organizador = (conta.email or "").strip().lower()

        lista_emails = list(dict.fromkeys(
            email
            for email in [
                email_organizador,
                *[
                    item.strip().lower()
                    for item in emails.replace(";", ",").split(",")
                    if item.strip()
                ]
            ]
            if email
        ))

        reuniao = ReuniaoAgenda.objects.create(
            conta=conta,
            uid=f"{uuid.uuid4()}",
            titulo=titulo,
            inicio=inicio,
            fim=fim,
            data=inicio.date(),
            hora_inicio=hora_inicio,
            hora_fim=hora_fim,
            organizador_email=conta.email,
            participantes=lista_emails,
            descricao=descricao,
            status="CONFIRMED",
        )

        for email in lista_emails:
            eh_organizador = email == email_organizador

            ParticipanteReuniao.objects.create(
                reuniao=reuniao,
                email=email,
                status="ACEITO" if eh_organizador else "PENDENTE",
                respondido_em=timezone.now() if eh_organizador else None,
            )
            
        for email in lista_emails:
            if email == email_organizador:
                continue

            try:
                enviar_convite_reuniao(reuniao, email)
                print(f"Convite processado para {email}")
            except Exception as e:
                print(f"Erro ao enviar convite para {email}: {e}")


    except Exception as e:
        messages.error(
            request,
            f"Erro ao criar reunião: {e}"
        )

    return redirect("agenda_reunioes")




from django.shortcuts import get_object_or_404, render
from django.utils import timezone

def responder_convite(request, token, resposta):
    participante = get_object_or_404(
        ParticipanteReuniao,
        token_resposta=token
    )

    respostas_validas = {
        "aceitar": "ACEITO",
        "talvez": "TALVEZ",
        "recusar": "RECUSADO",
    }

    if resposta not in respostas_validas:
        return render(request, "agenda/resposta_invalida.html")

    participante.status = respostas_validas[resposta]
    participante.respondido_em = timezone.now()
    participante.save(update_fields=["status", "respondido_em"])

    return render(request, "agenda/resposta_registrada.html", {
        "status": participante.get_status_display(),
        "reuniao": participante.reuniao,
    })
    
    

def editar_reuniao(request, reuniao_id):
    reuniao = get_object_or_404(
        ReuniaoAgenda,
        id=reuniao_id
    )

    if request.method == "POST":
        titulo = request.POST.get("titulo", "").strip()
        data = request.POST.get("data", "").strip()
        hora_inicio = request.POST.get("hora_inicio", "").strip()
        hora_fim = request.POST.get("hora_fim", "").strip()
        descricao = request.POST.get("descricao", "").strip()

        if not all([titulo, data, hora_inicio, hora_fim]):
            messages.error(
                request,
                "Preencha o título, a data e os horários."
            )
            return redirect("editar_reuniao", reuniao_id=reuniao.id)

        try:
            inicio = datetime.strptime(
                f"{data} {hora_inicio}",
                "%Y-%m-%d %H:%M"
            )
            fim = datetime.strptime(
                f"{data} {hora_fim}",
                "%Y-%m-%d %H:%M"
            )

            if fim <= inicio:
                messages.error(
                    request,
                    "O horário final deve ser posterior ao inicial."
                )
                return redirect(
                    "editar_reuniao",
                    reuniao_id=reuniao.id
                )

            inicio = timezone.make_aware(
                inicio,
                timezone.get_current_timezone()
            )
            fim = timezone.make_aware(
                fim,
                timezone.get_current_timezone()
            )

            reuniao.titulo = titulo
            reuniao.inicio = inicio
            reuniao.fim = fim
            reuniao.data = inicio.date()
            reuniao.hora_inicio = hora_inicio
            reuniao.hora_fim = hora_fim
            reuniao.descricao = descricao

            reuniao.save()

            messages.success(
                request,
                "Reunião atualizada com sucesso."
            )
            return redirect("agenda_reunioes")

        except ValueError:
            messages.error(
                request,
                "Data ou horário inválido."
            )
            return redirect("editar_reuniao", reuniao_id=reuniao.id)

    return render(
        request,
        "editar_reuniao.html",
        {"reuniao": reuniao}
    )
    

from pedidos.omie_service import processar_pedidos_etapa_20


def analisar_pedidos_producao(request):
    grupos = []
    erro = None

    if request.method == "POST":
        try:
            resultado = processar_pedidos_etapa_20()

            if resultado is not None and not resultado.empty:
                grupos = agrupar_resultado_producao(resultado)

        except Exception as e:
            erro = str(e)

    return render(
        request,
        "analisar_pedidos_producao.html",
        {
            "grupos": grupos,
            "total": len(grupos),
            "erro": erro,
        }
    )

    

def obter_produto_autorizado(codigo_pedido, codigo_produto):

    df = processar_pedidos_etapa_20()

    if df is None or df.empty:
        raise Exception("Nenhum dado encontrado na análise.")

    produto = df[
        (df["codigo_pedido"].astype(str) == str(codigo_pedido)) &
        (df["codigo_produto"].astype(str) == str(codigo_produto))
    ].copy()

    if produto.empty:
        raise Exception("Produto não encontrado no pedido.")

    return produto




@require_POST
def autorizar_op(request):

    codigo_pedido = request.POST.get("codigo_pedido")
    codigo_produto = request.POST.get("codigo_produto")

    tipo_operacao = request.POST.get(
        "tipo_operacao", "ENVASE_MANUAL"
    )

    peso_limite = request.POST.get(
        "peso_limite_batida", 350
    )

    try:
        if not codigo_pedido or not codigo_produto:
            raise Exception("Pedido ou produto não informado.")

        df_produto = obter_produto_autorizado(
            codigo_pedido,
            codigo_produto
        )

        if "status" not in df_produto.columns:
            raise Exception("Status do produto não encontrado.")

        status = (
            df_produto["status"]
            .astype(str)
            .str.upper()
            .str.strip()
        )

        if not status.eq("OK").all():
            raise Exception(
                "OP bloqueada: existem componentes sem estoque suficiente "
                "ou com erro de consulta."
            )

        # Valida a modalidade de produção
        if tipo_operacao not in ["ENVASE_MANUAL", "BATIDA_INTERNA"]:
            raise Exception("Modalidade de produção inválida.")

        if tipo_operacao == "BATIDA_INTERNA":
            try:
                peso_limite = float(peso_limite)
            except (TypeError, ValueError):
                raise Exception("Peso limite inválido.")

            if peso_limite <= 0:
                raise Exception("O peso limite deve ser maior que zero.")

        # Cria as OPs usando os identificadores determinísticos
        resultado = criar_ordem_producao(
            df_produto,
            tipo_operacao=tipo_operacao,
            peso_limite_batida=peso_limite
        )

        if resultado.get("sucesso"):

            messages.success(
                request,
                f"OP autorizada e enviada ao Omie. "
                f"Quantidade de OPs: {resultado['numero_ops']}."
            )

        else:

            ops_criadas = resultado.get("ops_criadas", [])

            if ops_criadas:
                messages.warning(
                    request,
                    f"Foram criadas {len(ops_criadas)} OP(s), "
                    "mas ocorreu uma falha durante o processamento. "
                    "Verifique no Omie antes de tentar novamente."
                )

            messages.error(
                request,
                f"Erro ao abrir OP: {resultado.get('erro')}"
            )

    except Exception as e:
        messages.error(request, str(e))

    return redirect("/producao/analisar/")




@require_POST
def autorizar_rc(request):

    codigo_pedido = request.POST.get("codigo_pedido")
    codigo_produto = request.POST.get("codigo_produto")

    modo_rc = request.POST.get("modo_rc", "todos")

    componentes_selecionados = request.POST.getlist(
        "componentes_selecionados"
    )

    try:
        df_produto = obter_produto_autorizado(
            codigo_pedido,
            codigo_produto
        )

        if "comprar" not in df_produto.columns:
            raise Exception("Dados de compra não encontrados.")

        df_faltantes = df_produto[
            pd.to_numeric(
                df_produto["comprar"],
                errors="coerce"
            ).fillna(0) > 0
        ].copy()

        if df_faltantes.empty:
            raise Exception(
                "Este produto não possui componentes pendentes de compra."
            )

        # Define quais componentes serão enviados
        if modo_rc == "selecionados":

            if not componentes_selecionados:
                raise Exception(
                    "Selecione pelo menos um componente para comprar."
                )

            # Confere se os códigos selecionados realmente possuem falta
            def normalizar_codigo(valor):
                if pd.isna(valor):
                    return ""

                return str(int(float(str(valor).replace(",", "."))))


            codigos_validos = set(
                df_faltantes["idProdMalha"].apply(normalizar_codigo)
            )

            codigos_recebidos = set(
                normalizar_codigo(codigo)
                for codigo in componentes_selecionados
            )

            if not codigos_recebidos.issubset(codigos_validos):
                raise Exception(
                    "Um ou mais componentes selecionados são inválidos "
                    "ou não possuem necessidade de compra."
                )

            df_autorizados = df_faltantes[
                df_faltantes["idProdMalha"].apply(normalizar_codigo).isin(
                    codigos_recebidos
                )
            ].copy()

        elif modo_rc == "todos":

            df_autorizados = df_faltantes.copy()

        else:
            raise Exception("Modo de requisição inválido.")

        resultado = criar_requisicao_compra(
            df_autorizados
        )

        if resultado.get("sucesso"):
            messages.success(
                request,
                "Requisição enviada ao Omie com sucesso."
            )
        else:
            messages.error(
                request,
                f"Erro ao gerar RC: {resultado.get('erro')}"
            )

    except Exception as e:
        messages.error(request, str(e))

    return redirect("/producao/analisar/")





def agrupar_resultado_producao(df):

    if df is None or df.empty:
        return []

    grupos = []

    for (codigo_pedido, codigo_produto), itens in df.groupby(
        ["codigo_pedido", "codigo_produto"],
        sort=False
    ):
        componentes = itens.to_dict("records")

        numero_pedido = componentes[0].get("numero_pedido")

        # PRIMEIRO: verifica se já existe OP aberta
        verificacao_op = verificar_op_aberta(
            codigo_produto,
            numero_pedido
        )

        op_existente = (
            verificacao_op
            if verificacao_op.get("existe")
            else None
        )

        # Se já existe OP, não analisamos estoque nem necessidade de RC
        if op_existente:
            acao = "OP_EXISTENTE"
            total_faltantes = 0

        else:
            # SEGUNDO: somente sem OP aberta, valida os materiais
            status = itens["status"].astype(str).str.upper()

            estrutura_valida = not status.isin([
                "SEM_ESTRUTURA",
                "ERRO_CONSULTA"
            ]).any()

            estoque_com_erro = status.isin([
                "ERRO_CONSULTA_ESTOQUE"
            ]).any()

            tem_falta = (
                pd.to_numeric(
                    itens.get("comprar", 0),
                    errors="coerce"
                ).fillna(0) > 0
            ).any()

            todos_ok = status.eq("OK").all()

            if not estrutura_valida or estoque_com_erro:
                acao = None
            elif todos_ok:
                acao = "OP"
            elif tem_falta:
                acao = "RC"
            else:
                acao = None

            total_faltantes = sum(
                1 for item in componentes
                if float(item.get("comprar") or 0) > 0
            )

        grupos.append({
            "codigo_pedido": codigo_pedido,
            "codigo_produto": codigo_produto,
            "numero_pedido": numero_pedido,
            "codigo_cliente": componentes[0].get("codigo_cliente"),
            "nome_cliente": componentes[0].get("nome_cliente"),
            "descricao_produto": componentes[0].get("descricao_produto"),
            "componentes": componentes,
            "total_componentes": len(componentes),
            "total_faltantes": total_faltantes,
            "acao": acao,
            "op_existente": op_existente,
            "erro_consulta_op": (
                verificacao_op.get("mensagem")
                if verificacao_op.get("erro")
                else None
            ),
        })

    return grupos



def etiquetas_view(request):

    produtos = []
    erro = None
    codigo_produto = ""

    if request.method == "POST":

        codigo_produto = request.POST.get(
            "codigo_produto", ""
        ).strip()

        if codigo_produto:
            try:
                produtos = buscar_etiquetas(codigo_produto)

                if not produtos:
                    erro = "Nenhum produto ou lote encontrado."

            except Exception as e:
                erro = f"Erro ao consultar produto: {str(e)}"

        else:
            erro = "Informe o código do produto."

    return render(
        request,
        "etiquetas.html",
        {
            "produtos": produtos,
            "erro": erro,
            "codigo_produto": codigo_produto,
        }
    )

    

def buscar_fornecedores_view(request):

    termo = request.GET.get("q", "").strip()

    if len(termo) < 3:
        return JsonResponse([], safe=False)

    try:
        fornecedores = buscar_fornecedores(termo)

        return JsonResponse(
            fornecedores,
            safe=False,
            json_dumps_params={"ensure_ascii": False}
        )

    except Exception as e:
        return JsonResponse(
            {"erro": str(e)},
            status=500
        )
