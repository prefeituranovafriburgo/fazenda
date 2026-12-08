"""Prévia local persistente: python manage.py runserver --settings=settings.preview."""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
PREVIEW_ROOT = BASE_DIR / '.preview'
PREVIEW_ROOT.mkdir(exist_ok=True)
SECRET_KEY = 'fazenda-preview-local-sem-uso-em-producao'
DEBUG = True
PORTAL_DEMO = True
ALLOWED_HOSTS = ['127.0.0.1', 'localhost', 'testserver']
INSTALLED_APPS = [
    'django.contrib.admin', 'django.contrib.auth', 'django.contrib.contenttypes',
    'django.contrib.sessions', 'django.contrib.messages', 'django.contrib.staticfiles',
    'financas', 'agenda_tributaria',
]
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'financas.middleware.PublicPageMetricsMiddleware',
    'financas.preview.PreviewQueueMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]
ROOT_URLCONF = 'settings.urls'
TEMPLATES = [{
    'BACKEND': 'django.template.backends.django.DjangoTemplates',
    'DIRS': [BASE_DIR / 'templates'],
    'APP_DIRS': False,
    'OPTIONS': {
        'loaders': ['django.template.loaders.filesystem.Loader', 'django.template.loaders.app_directories.Loader'],
        'context_processors': [
            'django.template.context_processors.request',
            'django.contrib.auth.context_processors.auth',
            'django.contrib.messages.context_processors.messages',
            'financas.context_processors.site_config',
        ],
    },
}]
DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': PREVIEW_ROOT / 'portal.sqlite3'}}
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
LANGUAGE_CODE = 'pt-br'
TIME_ZONE = 'America/Sao_Paulo'
USE_I18N = True
USE_TZ = True
STATIC_URL = '/static/'
STATIC_ROOT = PREVIEW_ROOT / 'static'
MEDIA_URL = '/media/'
MEDIA_ROOT = PREVIEW_ROOT / 'media'
EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'
SISTEMA_SENHAS_API_URL = 'http://127.0.0.1:9'
