import re
import uuid

from django.template.loader import render_to_string
from django.utils.cache import patch_cache_control, patch_vary_headers

from .models import AcessoPagina


ACCESS_SESSION_COOKIE = 'fazenda_access_session_id'


class PublicPageMetricsMiddleware:
    """Conta sessões por página pública e exibe os totais aos administradores."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        match = getattr(request, 'resolver_match', None)
        if (
            request.method != 'GET'
            or response.status_code != 200
            or response.streaming
            or not match
            or match.app_name != 'financas'
            or not response.get('Content-Type', '').startswith('text/html')
        ):
            return response

        patch_vary_headers(response, ('Cookie',))
        pagina = request.path_info
        if request.user.is_staff or request.user.is_superuser:
            panel = render_to_string('financas/includes/page_metrics.html', {
                'visitas': AcessoPagina.objects.filter(pagina=pagina).count(),
            })
            body, replacements = re.subn(
                r'</body\s*>',
                lambda match: panel + match.group(0),
                response.content.decode(response.charset),
                count=1,
                flags=re.IGNORECASE,
            )
            if replacements:
                response.content = body.encode(response.charset)
                if response.has_header('Content-Length'):
                    response['Content-Length'] = len(response.content)
            patch_cache_control(response, private=True, no_store=True)
            return response

        try:
            sessao_id = uuid.UUID(request.COOKIES.get(ACCESS_SESSION_COOKIE, ''))
        except (ValueError, AttributeError):
            sessao_id = uuid.uuid4()

        AcessoPagina.objects.get_or_create(pagina=pagina, sessao_id=sessao_id)
        if request.COOKIES.get(ACCESS_SESSION_COOKIE) != str(sessao_id):
            response.set_cookie(
                ACCESS_SESSION_COOKIE,
                str(sessao_id),
                httponly=True,
                samesite='Lax',
                secure=request.is_secure(),
            )
        return response
