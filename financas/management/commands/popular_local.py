from django.conf import settings
from django.core.management.base import CommandError

from .popular_demo import Command as PopularConteudo


class Command(PopularConteudo):
    help = 'Preenche o banco local configurado com os serviços, notícias, documentos e links do portal.'

    def validate_database(self):
        database = settings.DATABASES['default']
        engine = database['ENGINE']
        if engine == 'django.db.backends.sqlite3':
            return
        if engine == 'django.db.backends.mysql' and database.get('HOST', '') in {'', 'localhost', '127.0.0.1', '::1'}:
            return
        raise CommandError('Este comando preenche apenas o banco local configurado (SQLite ou MySQL em localhost).')
