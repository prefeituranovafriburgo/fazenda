"""Carrega a referência do portal atual somente na prévia local."""
import json
from datetime import date, datetime, time
from pathlib import Path
from shutil import copyfile

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from agenda_tributaria.models import AgendaTributaria
from financas.models import (
    AcessoRapido, Classe_Formulario, Formularios, LinkRodape,
    NoticiasFazenda, PaginasRelacionadas, Servico, SiteConfiguracao,
)


class Command(BaseCommand):
    help = 'Carrega na prévia os serviços, notícias, PDFs e agenda de referência do portal atual.'

    def validate_database(self):
        if not getattr(settings, 'PORTAL_DEMO', False):
            raise CommandError('Use --settings=settings.preview para carregar a prévia.')
        if settings.DATABASES['default']['ENGINE'] != 'django.db.backends.sqlite3':
            raise CommandError('A prévia exige um banco SQLite local.')

    @transaction.atomic
    def handle(self, *args, **options):
        self.validate_database()
        reference = json.loads(Path(__file__).with_name('portal_reference.json').read_text(encoding='utf-8'))
        demo = json.loads(Path(__file__).with_name('portal_demo_content.json').read_text(encoding='utf-8'))
        source_media = Path(settings.BASE_DIR) / 'settings' / 'media'
        media = Path(settings.MEDIA_ROOT)

        def asset(relative):
            source = source_media / relative
            target = media / relative
            if not source.is_file():
                raise CommandError(f'Arquivo de referência ausente: {relative}')
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                copyfile(source, target)
            return relative

        def static_asset(relative):
            source = Path(settings.BASE_DIR) / 'financas' / 'static' / 'images' / relative
            target = media / 'demo' / relative
            if not source.is_file():
                raise CommandError(f'Imagem da prévia ausente: {relative}')
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                copyfile(source, target)
            return 'demo/' + relative

        owner, _ = get_user_model().objects.get_or_create(
            username='conteudo-demonstracao', defaults={'is_active': False},
        )
        config, _ = SiteConfiguracao.objects.get_or_create(pk=1)
        defaults = {
            'telefone': '(22) 2525-9100', 'whatsapp': '552225259100',
            'endereco': 'Av. Alberto Braune, 225 · Centro<br>Nova Friburgo · RJ, 28613-001',
            'link_instagram': 'https://www.instagram.com/sefaz.nf/',
            'link_site': reference['source'],
        }
        for field, value in defaults.items():
            if not getattr(config, field):
                setattr(config, field, value)
        config.save()

        for order, item in enumerate(reference['services']):
            service, _ = Servico.objects.get_or_create(titulo=item['title'], defaults={
                'descricao': demo['service_descriptions'][item['title']], 'icone': item['icon'],
                'link': item['url'], 'ordem': order, 'user_inclusao': owner,
            })
            if not service.descricao:
                service.descricao = demo['service_descriptions'][item['title']]
                service.save(update_fields=['descricao'])
        for order, item in enumerate(reference['articles']):
            news, created = NoticiasFazenda.objects.get_or_create(slug=item['slug'], defaults={
                'titulo': item['title'], 'resumo': item['summary'],
                'banner_pequeno': asset(item['thumbnail']), 'banner_carrossel': asset(item['banner']),
                'destaque': True, 'ordem_carrossel': order,
                'corpo_da_noticia': demo['reference_article_bodies'].get(item['slug'], item['body']),
            })
            if not created and news.corpo_da_noticia == item['body']:
                news.corpo_da_noticia = demo['reference_article_bodies'].get(item['slug'], item['body'])
                news.save(update_fields=['corpo_da_noticia'])
            if created:
                published = timezone.make_aware(datetime.combine(date.fromisoformat(item['date']), time(12)))
                NoticiasFazenda.objects.filter(pk=news.pk).update(dt_inclusao=published, dt_atualizacao=published)
        for item in demo['articles']:
            image = static_asset(item['image'])
            news, created = NoticiasFazenda.objects.get_or_create(slug=item['slug'], defaults={
                'titulo': item['title'], 'resumo': item['summary'],
                'banner_pequeno': image, 'banner_carrossel': image,
                'corpo_da_noticia': item['body'], 'autor': 'Conteúdo de demonstração',
                'destaque': False,
            })
            if created:
                published = timezone.make_aware(datetime.combine(date.fromisoformat(item['date']), time(12)))
                NoticiasFazenda.objects.filter(pk=news.pk).update(dt_inclusao=published, dt_atualizacao=published)
        for item in demo['related_pages']:
            kind, relative = item['image'].split(':', 1)
            image = asset(relative) if kind == 'media' else static_asset(relative)
            PaginasRelacionadas.objects.get_or_create(titulo=item['title'], defaults={
                'link': item['url'], 'imagem': image,
            })
        for item in reference['form_groups']:
            group, _ = Classe_Formulario.objects.get_or_create(div_id=item['key'], defaults={'nome': item['name']})
            for document in item['documents']:
                Formularios.objects.get_or_create(
                    classe=group, arquivo=asset(document['file']), defaults={'titulo': document['title']},
                )
        for item in reference['agenda']:
            AgendaTributaria.objects.get_or_create(
                data=date.fromisoformat(item['date']), titulo=item['title'],
                defaults={'descricao': item['description']},
            )
        for item in reference['quick_access']:
            AcessoRapido.objects.get_or_create(titulo=item['title'], defaults={'icone': item['icon'], 'link': item['url']})
        for order, item in enumerate(reference['footer_links']):
            LinkRodape.objects.get_or_create(titulo=item['title'], defaults={
                'tipo': item['kind'], 'url': item['url'], 'ordem': order, 'abrir_em_nova_aba': True,
            })
        for model in (Servico, NoticiasFazenda, Classe_Formulario, Formularios, AgendaTributaria, AcessoRapido, PaginasRelacionadas, LinkRodape):
            self.stdout.write(f'{model._meta.verbose_name_plural}: {model.objects.count()}')
        self.stdout.write(self.style.SUCCESS('Conteúdo carregado no banco configurado. Cadastros existentes foram preservados.'))
