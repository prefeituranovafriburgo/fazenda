from datetime import datetime
from html import unescape
import re
from urllib.parse import urlencode

from django.conf import settings
from django.utils.html import strip_tags
from .models import SiteConfiguracao, LinkRodape

def site_config(request):
    config, _ = SiteConfiguracao.objects.get_or_create(pk=1)
    address_html = config.endereco or 'Av. Alberto Braune, 225, Centro, Nova Friburgo, RJ, 28613-001'
    # Preserve the separation between lines in the address edited through the admin.
    address_lines = re.sub(r'<br\s*/?>|</(?:p|div)>', ' ', address_html, flags=re.IGNORECASE)
    address = ' '.join(unescape(strip_tags(address_lines)).split())
    return {
        'site_config': config,
        'ano_atual': datetime.now().year,
        'links_plataformas': LinkRodape.objects.filter(ativo=True, tipo='PLATAFORMA').order_by('ordem'),
        'links_sistemas': LinkRodape.objects.filter(ativo=True, tipo='SISTEMA').order_by('ordem'),
        'portal_demo': getattr(settings, 'PORTAL_DEMO', False),
        'footer_phone_uri': re.sub(r'[^0-9+]', '', config.telefone or ''),
        'footer_map_url': 'https://maps.google.com/maps?' + urlencode({'q': address, 'z': 15, 'output': 'embed'}),
        'footer_directions_url': 'https://www.google.com/maps/dir/?' + urlencode({'api': 1, 'destination': address}),
    }
