import uuid
from io import StringIO
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.http import HttpResponse, JsonResponse, StreamingHttpResponse
from django.test import Client, RequestFactory, TestCase, modify_settings, override_settings
from django.core.management import call_command
from django.core.management.base import CommandError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from .middleware import ACCESS_SESSION_COOKIE, PublicPageMetricsMiddleware
from .models import (
    AcessoPagina, Classe_Formulario, Formularios, NoticiasFazenda,
    Servico, SiteConfiguracao, PaginasRelacionadas,
)


@modify_settings(MIDDLEWARE={'remove': 'financas.preview.PreviewQueueMiddleware'})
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
            reverse('financas:servicos_lista'), reverse('financas:noticias_lista'),
            reverse('financas:agenda'),
            reverse('financas:acessibilidade'),
            reverse('financas:noticia_detalhe', args=[self.noticia.slug]),
            reverse('financas:acompanhar_senha', args=[42]),
        ]
        for url in urls:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, 'https://vlibras.gov.br/app/vlibras-plugin.js', count=1)
                self.assertContains(response, 'id="accessibility-panel"', count=1)
                self.assertContains(response, 'href="#conteudo"')
                self.assertContains(response, 'href="#rodape"')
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

    def test_accessibility_guide_is_public_and_explains_limits_and_keyboard(self):
        response = self.client.get(reverse('financas:acessibilidade'))
        self.assertContains(response, 'Navegação por teclado')
        self.assertContains(response, 'Page Up/Page Down')
        self.assertContains(response, 'não representa uma certificação')
        self.assertContains(response, 'name="portal-theme" value="dark"')
        self.assertNotContains(response, 'class="contact-band"')

    def test_related_page_admin_accepts_both_themes_and_optional_dark_image(self):
        self.admin.is_superuser = True
        self.admin.save()
        self.client.force_login(self.admin)
        gif = bytes.fromhex('47494638396101000100800000000000ffffff21f90401000000002c00000000010001000002024401003b')
        with TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            response = self.client.post(reverse('admin:financas_paginasrelacionadas_add'), {
                'titulo': 'Página com dois temas', 'link': 'https://example.org/',
                'imagem': SimpleUploadedFile('claro.gif', gif, content_type='image/gif'),
                'imagem_escura': SimpleUploadedFile('escuro.gif', gif, content_type='image/gif'),
                '_save': 'Salvar',
            })
            self.assertEqual(response.status_code, 302)
            page = PaginasRelacionadas.objects.get(titulo='Página com dois temas')
            original = page.imagem.name
            home = self.client.get('/')
            self.assertContains(home, page.imagem.url)
            self.assertContains(home, page.imagem_escura.url)
            self.assertContains(home, 'class="related-theme-dark"')
            response = self.client.post(reverse('admin:financas_paginasrelacionadas_change', args=[page.pk]), {
                'titulo': page.titulo, 'link': page.link,
                'imagem_escura-clear': 'on', '_save': 'Salvar',
            })
            self.assertEqual(response.status_code, 302)
            page.refresh_from_db()
            self.assertFalse(page.imagem_escura)
            self.assertEqual(page.imagem.name, original)
            home = self.client.get('/')
            self.assertContains(home, page.imagem.url)
            self.assertNotContains(home, '<img class="related-theme-dark"')

    @patch('financas.views.requests.get')
    def test_queue_supports_pausing_updates_without_reloading_page(self, api_get):
        api_get.return_value = Mock(status_code=200)
        api_get.return_value.json.return_value = {
            'numero': 'A012', 'status': 'AGUARDANDO', 'botao_nome': 'IPTU',
            'senhas_na_frente': 3,
        }
        response = self.client.get(reverse('financas:acompanhar_senha', args=[42]))
        self.assertContains(response, 'A012')
        self.assertContains(response, 'Pausar atualizações')
        self.assertContains(response, 'id="queue-live-panel"')
        self.assertContains(response, 'js/queue.js')
        self.assertNotContains(response, 'location.reload')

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

    def test_registered_services_and_tax_destinations_remain_available(self):
        Servico.objects.create(
            titulo='Tributos municipais', icone='fa-landmark',
            user_inclusao=self.admin,
        )
        Servico.objects.create(
            titulo='Serviço externo', icone='fa-file',
            link='https://servicos.example.org/consulta/', user_inclusao=self.admin,
        )
        response = self.client.get('/')
        self.assertContains(response, 'https://servicos.example.org/consulta/')
        self.assertContains(response, 'Tributos municipais')
        self.assertContains(response, 'IPTU - 2026')
        self.assertContains(response, 'idFunc=2009d4d2-2597-4bc8-bc3d-d40761be7489')
        self.assertContains(response, 'Emissão de Pagamentos (Dívida Ativa)')

    def test_form_categories_keep_their_document_downloads(self):
        category = Classe_Formulario.objects.create(nome='Requerimentos', div_id='req')
        document = Formularios.objects.create(
            classe=category, titulo='Atualização cadastral',
            arquivo='formularios/atualizacao.pdf',
        )
        response = self.client.get('/formularios/')
        self.assertContains(response, 'Requerimentos')
        self.assertContains(response, 'Atualização cadastral')
        self.assertContains(response, document.arquivo.url)
        self.assertContains(response, 'aria-controls="req-content"')
        self.assertContains(response, 'id="req-content"')

    @patch('financas.views.requests.get')
    def test_queue_preserves_status_details_and_automatic_refresh(self, api_get):
        labels = {
            'AGUARDANDO': 'Aguardando', 'CHAMADA': 'Chamada!',
            'ATENDENDO': 'Em atendimento', 'CONCLUIDO': 'Concluído',
            'NAO_COMPARECEU': 'Não compareceu', 'CANCELADA': 'Cancelada',
        }
        for status, label in labels.items():
            with self.subTest(status=status):
                api_get.return_value = Mock(status_code=200, json=lambda: {
                    'numero': 'A042', 'botao_nome': 'Tributos', 'status': status,
                    'senhas_na_frente': 3, 'ultima_chamada_numero': 'A038',
                    'ultima_chamada_guiche': '2',
                })
                response = self.client.get('/acompanhar-senha/42/')
                self.assertContains(response, 'A042')
                self.assertContains(response, label)
                self.assertContains(response, 'A038')
                self.assertContains(response, 'Guichê 2')
                self.assertContains(response, 'js/queue.js')
                self.assertContains(response, 'Pausar atualizações')
                self.assertNotContains(response, 'location.reload')
                if status == 'AGUARDANDO':
                    self.assertContains(response, 'Pessoas na sua frente')
                else:
                    self.assertNotContains(response, 'Pessoas na sua frente')
                if status in ('CHAMADA', 'ATENDENDO'):
                    self.assertContains(response, 'Dirija-se ao guichê.')
        api_get.return_value = Mock(status_code=404)
        response = self.client.get('/acompanhar-senha/42/')
        self.assertContains(response, 'Senha não encontrada.')
        self.assertNotContains(response, 'location.reload()')


class DemoPopulationTests(TestCase):
    def test_demo_load_requires_preview_settings(self):
        with override_settings(PORTAL_DEMO=False):
            with self.assertRaises(CommandError):
                call_command('popular_demo', stdout=StringIO())
        self.assertFalse(Servico.objects.exists())
        self.assertFalse(NoticiasFazenda.objects.exists())

    def test_demo_load_is_complete_repeatable_and_preserves_edits(self):
        from agenda_tributaria.models import AgendaTributaria
        from .models import AcessoRapido, LinkRodape, PaginasRelacionadas
        models = [Servico, NoticiasFazenda, Classe_Formulario, Formularios,
                  AgendaTributaria, AcessoRapido, PaginasRelacionadas, LinkRodape]
        with TemporaryDirectory() as media, override_settings(PORTAL_DEMO=True, MEDIA_ROOT=media):
            call_command('popular_demo', stdout=StringIO())
            counts = [model.objects.count() for model in models]
            self.assertEqual(counts, [6, 6, 6, 27, 3, 3, 4, 5])
            for document in Formularios.objects.all():
                self.assertTrue(document.arquivo.storage.exists(document.arquivo.name))
            for news in NoticiasFazenda.objects.all():
                self.assertTrue(news.banner_pequeno.storage.exists(news.banner_pequeno.name))
            service = Servico.objects.get(titulo='Tributos Municipais')
            service.descricao = 'Descrição revisada pelo administrador'
            service.save()
            config = SiteConfiguracao.objects.get(pk=1)
            config.telefone = 'Contato personalizado'
            config.save()
            call_command('popular_demo', stdout=StringIO())
            self.assertEqual([model.objects.count() for model in models], counts)
            service.refresh_from_db()
            config.refresh_from_db()
            self.assertEqual(service.descricao, 'Descrição revisada pelo administrador')
            self.assertEqual(config.telefone, 'Contato personalizado')
            self.assertFalse(get_user_model().objects.filter(is_staff=True).exists())
            self.assertFalse(AgendaTributaria.objects.filter(titulo__startswith='Demonstração').exists())


    def test_home_keeps_reference_services_and_nfse_in_news(self):
        import json
        from pathlib import Path
        from bs4 import BeautifulSoup
        from django.conf import settings
        reference = json.loads((Path(settings.BASE_DIR) / 'financas/management/commands/portal_reference.json').read_text(encoding='utf-8'))
        with TemporaryDirectory() as media, override_settings(PORTAL_DEMO=True, MEDIA_ROOT=media):
            call_command('popular_demo', stdout=StringIO())
            response = self.client.get('/')
            self.assertEqual(response.status_code, 200)
            page = BeautifulSoup(response.content, 'html.parser')
            cards = page.select('#servicos .service-card')
            self.assertEqual([card.find('h3').get_text() for card in cards], [item['title'] for item in reference['services']])
            self.assertEqual(cards[0].name, 'button')
            self.assertIsNone(cards[0].select_one('.card-arrow'))
            for card in cards[1:-1]:
                self.assertEqual(card.get('target'), '_blank')
                self.assertIsNotNone(card.select_one('.card-arrow'))
            self.assertIsNone(cards[-1].get('target'))
            self.assertIsNone(cards[-1].select_one('.card-arrow'))
            for card, item in zip(cards[1:], reference['services'][1:]):
                self.assertEqual(card['href'], item['url'])
            self.assertFalse(page.select('.digital-feature, .hero-shortcuts'))
            self.assertFalse(page.select('#portal-navigation a[href="/nfs-e/"]'))
            self.assertEqual(len(page.select('#noticias .news-card')), 7)
            self.assertEqual(len(page.select('#noticias .carousel-slide')), 3)
            self.assertEqual(page.select_one('#noticias .news-card[href="/nfs-e/"] h3').get_text(), 'Migração para a NFS-e Nacional')
            self.assertTrue(page.select('#noticias a[href="/noticia/emissao-de-nota-fiscal/"]'))
            self.assertLess(str(page).index('id="servicos"'), str(page).index('id="noticias"'))
            self.assertLess(str(page).index('id="noticias"'), str(page).index('id="agenda"'))
            self.assertTrue(page.select('#portal-navigation a[href="/noticias/"]'))


    def test_menu_opens_populated_pages_without_home_anchors(self):
        from bs4 import BeautifulSoup
        with TemporaryDirectory() as media, override_settings(PORTAL_DEMO=True, MEDIA_ROOT=media):
            call_command('popular_demo', stdout=StringIO())
            for path in ['/', '/servicos/', '/noticias/', '/agenda/', '/formularios/']:
                with self.subTest(path=path):
                    response = self.client.get(path)
                    self.assertEqual(response.status_code, 200)
                    page = BeautifulSoup(response.content, 'html.parser')
                    links = page.select('#portal-navigation a')
                    self.assertTrue(all('#' not in link['href'] for link in links))
                    self.assertTrue(page.select_one(f'#portal-navigation a[href="{path}"][aria-current="page"]'))
            services = BeautifulSoup(self.client.get('/servicos/').content, 'html.parser')
            self.assertEqual(len(services.select('.service-card')), 6)
            self.assertTrue(services.select_one('dialog#tributosModal'))
            news = BeautifulSoup(self.client.get('/noticias/').content, 'html.parser')
            self.assertEqual(len(news.select('.news-card')), 7)
            self.assertTrue(news.select_one('.news-card[href="/nfs-e/"]'))
            response = self.client.get('/agenda/')
            self.assertContains(response, '10ª parcela')
            self.assertContains(response, 'calendar-grid')
            self.assertEqual(self.client.get('/agenda/api/?data=2026-12-10').status_code, 200)
            self.assertEqual(self.client.get('/agenda/api-calendario/?mes=12&ano=2026').status_code, 200)
            related = BeautifulSoup(self.client.get('/').content, 'html.parser')
            self.assertEqual(len(related.select('.related-link')), 4)

    def test_calendar_pages_validate_dates_and_handle_short_months(self):
        for path in ['/', '/agenda/']:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path, {'mes': 2, 'ano': 2027}).status_code, 200)
                self.assertEqual(self.client.get(path, {'mes': 13, 'ano': 2026}).status_code, 404)
                self.assertEqual(self.client.get(path, {'mes': 2, 'ano': 2026, 'dia': 31}).status_code, 404)


class LocalPopulationTests(TestCase):
    def test_populates_configured_local_database_without_preview_settings(self):
        with TemporaryDirectory() as media, override_settings(PORTAL_DEMO=False, MEDIA_ROOT=media):
            call_command('popular_local', stdout=StringIO())
            self.assertEqual(Servico.objects.count(), 6)
            self.assertEqual(Formularios.objects.count(), 27)
            call_command('popular_local', stdout=StringIO())
            self.assertEqual(Servico.objects.count(), 6)
            self.assertEqual(Formularios.objects.count(), 27)

    def test_local_command_checks_mysql_host(self):
        from .management.commands.popular_local import Command
        with patch('financas.management.commands.popular_local.settings') as local_settings:
            local_settings.DATABASES = {'default': {'ENGINE': 'django.db.backends.mysql', 'HOST': 'localhost'}}
            Command().validate_database()
            local_settings.DATABASES['default']['HOST'] = 'db.example.invalid'
            with self.assertRaises(CommandError):
                Command().validate_database()
