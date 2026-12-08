import uuid
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.http import HttpResponse, JsonResponse, StreamingHttpResponse
from django.test import Client, RequestFactory, TestCase
from django.urls import reverse

from .middleware import ACCESS_SESSION_COOKIE, PublicPageMetricsMiddleware
from .models import AcessoPagina, NoticiasFazenda, SiteConfiguracao


class PublicPageMetricsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = get_user_model().objects.create_user('administrador', is_staff=True)
        cls.user = get_user_model().objects.create_user('visitante')
        cls.noticia = NoticiasFazenda.objects.create(
            titulo='Notícia de teste', slug='noticia-de-teste', resumo='Resumo',
            corpo_da_noticia='Conteúdo', ativa=True,
            banner_pequeno='noticias/thumbnails/teste.png',
            banner_carrossel='noticias/banners/teste.png',
        )
        SiteConfiguracao.objects.get_or_create(pk=1)

    def test_reload_and_calendar_parameters_do_not_duplicate_visits(self):
        first = self.client.get('/')
        self.assertEqual(first.status_code, 200)
        self.client.get('/')
        self.client.get('/?mes=12&ano=2026&dia=8')
        self.assertEqual(AcessoPagina.objects.filter(pagina='/').count(), 1)
        cookie = first.cookies[ACCESS_SESSION_COOKIE]
        self.assertTrue(cookie['httponly'])
        self.assertEqual(cookie['samesite'], 'Lax')
        self.assertEqual(cookie['max-age'], '')
        self.assertNotContains(first, 'fazenda-page-metrics')

    def test_different_browsers_and_pages_count_separately(self):
        self.client.get('/')
        self.client.get('/dte/')
        Client().get('/')
        self.assertEqual(AcessoPagina.objects.filter(pagina='/').count(), 2)
        self.assertEqual(AcessoPagina.objects.filter(pagina='/dte/').count(), 1)

    def test_staff_sees_each_page_total_without_adding_visits(self):
        self.client.get('/')
        self.client.get('/dte/')
        Client().get('/dte/')
        self.client.force_login(self.admin)
        for path, count in [('/', 1), ('/dte/', 2), ('/nfs-e/', 0)]:
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertContains(response, 'fazenda-page-metrics')
                self.assertContains(response, f'Pessoas que acessaram: <b>{count}</b>')
                self.assertIn('private', response['Cache-Control'])
                self.assertIn('no-store', response['Cache-Control'])
        self.assertEqual(AcessoPagina.objects.count(), 3)

    def test_regular_authenticated_user_is_counted_without_seeing_metrics(self):
        self.client.force_login(self.user)
        response = self.client.get('/dte/')
        self.assertEqual(AcessoPagina.objects.count(), 1)
        self.assertNotContains(response, 'fazenda-page-metrics')

    def test_superuser_sees_metrics(self):
        self.admin.is_superuser = True
        self.admin.is_staff = False
        self.admin.save()
        self.client.force_login(self.admin)
        self.assertContains(self.client.get('/dte/'), 'fazenda-page-metrics')
        self.assertEqual(AcessoPagina.objects.count(), 0)

    def test_invalid_cookie_is_replaced_and_https_cookie_is_secure(self):
        self.client.cookies[ACCESS_SESSION_COOKIE] = 'invalido'
        response = self.client.get('/dte/', secure=True)
        cookie = response.cookies[ACCESS_SESSION_COOKIE]
        self.assertTrue(cookie['secure'])
        self.assertEqual(AcessoPagina.objects.get().sessao_id, uuid.UUID(cookie.value))
        self.client.get('/dte/', secure=True)
        self.assertEqual(AcessoPagina.objects.count(), 1)

    @patch('financas.views.requests.get')
    def test_every_public_page_has_vlibras_and_is_tracked(self, api_get):
        api_get.return_value = Mock(status_code=404)
        urls = [
            reverse('financas:home'), reverse('financas:nfse'),
            reverse('financas:dte'), reverse('financas:formularios'),
            reverse('financas:cadastramento'),
            reverse('financas:noticia_detalhe', args=[self.noticia.slug]),
            reverse('financas:acompanhar_senha', args=[42]),
        ]
        for url in urls:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, 'https://vlibras.gov.br/app/vlibras-plugin.js', count=1)
                self.assertTrue(AcessoPagina.objects.filter(pagina=url).exists())
        self.assertEqual(AcessoPagina.objects.count(), len(urls))
        # A atualização automática da fila usa o mesmo identificador.
        self.client.get(urls[-1])
        self.assertEqual(AcessoPagina.objects.filter(pagina=urls[-1]).count(), 1)
        self.client.force_login(self.admin)
        for url in urls:
            with self.subTest(admin_url=url):
                self.assertContains(self.client.get(url), 'Pessoas que acessaram: <b>1</b>')
        self.assertEqual(AcessoPagina.objects.count(), len(urls))

    def test_admin_has_vlibras_but_is_not_tracked(self):
        response = self.client.get('/admin/login/')
        self.assertContains(response, 'https://vlibras.gov.br/app/vlibras-plugin.js', count=1)
        self.assertNotContains(response, 'fazenda-page-metrics')
        self.assertEqual(AcessoPagina.objects.count(), 0)

    def test_api_errors_head_and_post_are_not_tracked(self):
        self.assertEqual(self.client.get('/agenda/api/?data=2026-12-08').status_code, 200)
        self.assertEqual(self.client.get('/noticia/inexistente/').status_code, 404)
        self.assertEqual(self.client.get('/pagina-inexistente/').status_code, 404)
        self.client.head('/dte/')
        self.client.post('/dte/')
        self.assertEqual(AcessoPagina.objects.count(), 0)
        self.assertNotIn(ACCESS_SESSION_COOKIE, self.client.cookies)

    def test_non_html_errors_redirects_and_streams_are_not_tracked(self):
        responses = [
            JsonResponse({'ok': True}), HttpResponse(status=302),
            HttpResponse(status=500), StreamingHttpResponse(iter([b'conteudo'])),
        ]
        for response in responses:
            with self.subTest(response=type(response), status=response.status_code):
                request = RequestFactory().get('/dte/')
                request.user = AnonymousUser()
                request.resolver_match = SimpleNamespace(app_name='financas')
                PublicPageMetricsMiddleware(lambda request: response)(request)
                self.assertNotIn(ACCESS_SESSION_COOKIE, response.cookies)
        self.assertEqual(AcessoPagina.objects.count(), 0)
