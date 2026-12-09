from django.shortcuts import render, get_object_or_404
from django.http import Http404
from django.conf import settings
from .models import Servico, PaginasRelacionadas, AcessoRapido, SiteConfiguracao, LinkRodape, NoticiasFazenda, Classe_Formulario, Formularios
import calendar
import requests
from datetime import date, datetime
from agenda_tributaria.models import AgendaTributaria
from django.apps import apps

# Create your views here.

MESES_PT_BR = {
    1: "Janeiro",
    2: "Fevereiro",
    3: "Março",
    4: "Abril",
    5: "Maio",
    6: "Junho",
    7: "Julho",
    8: "Agosto",
    9: "Setembro",
    10: "Outubro",
    11: "Novembro",
    12: "Dezembro",
}

def _calendar_context(request):
    hoje = date.today()
    try:
        mes = int(request.GET.get('mes', hoje.month))
        ano = int(request.GET.get('ano', hoje.year))
        ultimo_dia = calendar.monthrange(ano, mes)[1]
        dia = int(request.GET.get('dia', min(hoje.day, ultimo_dia)))
        selecionada = date(ano, mes, dia)
    except (TypeError, ValueError, OverflowError):
        raise Http404('Data inválida para a agenda.')
    eventos = AgendaTributaria.objects.filter(data__year=ano, data__month=mes).order_by('data', 'id')
    # Na prévia, abra uma data preenchida para que o calendário possa ser avaliado.
    if getattr(settings, 'PORTAL_DEMO', False) and 'dia' not in request.GET:
        primeiro = eventos.first()
        if primeiro:
            selecionada = primeiro.data
    return {
        'ano': ano, 'mes': mes, 'mes_nome': MESES_PT_BR[mes],
        'dias_mes': list(calendar.Calendar(calendar.SUNDAY).itermonthdays(ano, mes)),
        'dia_selecionado': selecionada.day, 'data_selecionada': selecionada,
        'dias_com_obrigacao': list(eventos.values_list('data__day', flat=True).distinct()),
        'dia_hoje': hoje.day if hoje.month == mes and hoje.year == ano else None,
        'mes_anterior': mes - 1 if mes > 1 else 12,
        'ano_anterior': ano if mes > 1 else ano - 1,
        'mes_proximo': mes + 1 if mes < 12 else 1,
        'ano_proximo': ano if mes < 12 else ano + 1,
        'obrigacoes': eventos.filter(data=selecionada),
    }


def index(request):
    context = _calendar_context(request)
    context.update({
        'titulo': 'Fazenda',
        'servicos': Servico.objects.filter(ativo=True),
        'noticias': NoticiasFazenda.objects.filter(ativa=True).order_by('-dt_inclusao'),
        'noticias_destaque': NoticiasFazenda.objects.filter(ativa=True, destaque=True).order_by('ordem_carrossel'),
        'paginas_relacionadas': PaginasRelacionadas.objects.all(),
        'acessos_rapidos': AcessoRapido.objects.all(),
    })
    return render(request, 'financas/index.html', context)


def servicos_lista(request):
    return render(request, 'financas/servicos.html', {
        'servicos': Servico.objects.filter(ativo=True),
    })


def noticias_lista(request):
    return render(request, 'financas/noticias_lista.html', {
        'noticias': NoticiasFazenda.objects.filter(ativa=True).order_by('-dt_inclusao'),
    })


def agenda_tributaria(request):
    return render(request, 'financas/agenda.html', _calendar_context(request))


def acessibilidade(request):
    return render(request, 'financas/acessibilidade.html')


def nfse(request):
    context = {

    }
    return render(request, 'financas/nfse.html', context)

def dte(request):
    context = {
        'titulo': 'Domicílio Tributário Eletrônico',
    }
    return render(request, 'financas/dte.html', context)

def cadastramento(request):
    context = {
        'titulo': 'Passo a passo: Cadastramento no Emissor Nacional',
    }
    return render(request, 'financas/cadastramento.html', context)

def noticia_detalhe(request, slug):
    """Exibe o detalhe de uma notícia"""
    noticia = get_object_or_404(NoticiasFazenda, slug=slug, ativa=True)
    
    # Incrementa visualizações
    noticia.incrementar_visualizacoes()
    
    # Obter todas as notícias ativas ordenadas por data (mais recentes primeiro)
    todas_noticias = NoticiasFazenda.objects.filter(ativa=True).order_by('-dt_inclusao')
    noticias_list = list(todas_noticias)
    
    # Encontrar índice da notícia atual
    indice_atual = None
    for i, n in enumerate(noticias_list):
        if n.id == noticia.id:
            indice_atual = i
            break
    
    # Próxima notícia (índice anterior, pois está ordenada por data DESC)
    proxima_noticia = noticias_list[indice_atual - 1] if indice_atual is not None and indice_atual > 0 else None
    
    # Notícia anterior (índice posterior)
    noticia_anterior = noticias_list[indice_atual + 1] if indice_atual is not None and indice_atual < len(noticias_list) - 1 else None
    
    context = {
        'noticia': noticia,
        'proxima_noticia': proxima_noticia,
        'noticia_anterior': noticia_anterior,
        'noticias_relacionadas': [item for item in noticias_list if item.pk != noticia.pk][:3],
    }
    return render(request, 'financas/noticia_detalhe.html', context)


def formularios(request):
    classes = Classe_Formulario.objects.all()
    
    context = {
        'classes': classes,
    }
    return render(request, 'financas/formularios.html', context)


def acompanhar_senha(request, senha_id):
    """Página pública para acompanhar posição na fila via QR code.
    Consome a API do sistema_senhas2."""
    api_base = getattr(settings, 'SISTEMA_SENHAS_API_URL', 'http://localhost:8001')
    api_url = f"{api_base}/senhas/api/acompanhar/{senha_id}/"

    dados = None
    erro = None
    try:
        resp = requests.get(api_url, timeout=5)
        if resp.status_code == 200:
            dados = resp.json()
        elif resp.status_code == 404:
            erro = 'Senha não encontrada.'
        else:
            erro = 'Não foi possível consultar a senha no momento.'
    except requests.RequestException:
        erro = 'Serviço de senhas indisponível no momento.'

    context = {
        'dados': dados,
        'erro': erro,
        'senha_id': senha_id,
    }
    return render(request, 'financas/acompanhar_senha.html', context)
