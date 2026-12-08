# Fazenda

Projeto Django modular para gerenciar recursos e funcionalidades do site "Fazenda".

**Sumário**

- **Sobre:** descrição do projeto
- **Requisitos:** dependências e versões
- **Instalação rápida:** comandos para rodar localmente
- **Configuração:** arquivo de variáveis e exemplos
- **Execução:** migrações, criação de superusuário e servidor


## Sobre

Aplicação Django organizada por apps (por exemplo: `financas`, `agenda_tributaria`).

## Requisitos

- Python 3.10+ (ou 3.8+ compatível)
- pip   
- virtualenv ou venv (recomendado)
- MySQL em produção

As dependências do projeto estão listadas em [requirements.txt](requirements.txt).

## Instalação rápida (Windows)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Configuração (.envvars.yaml)

O projeto carrega variáveis a partir de um arquivo YAML chamado `.envvars.yaml`. A leitura é feita por [settings/envvars.py](settings/envvars.py).


## Banco de dados

- `sqlite_mode: true` → banco SQLite local criado em `settings/` (arquivo .db).
- `sqlite_mode: false` → configurações MySQL usando `db_name`, `db_user`, `db_pw`, `db_host`, `db_port`.


## Executando localmente

```powershell
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Coletar arquivos estáticos (pré-deploy):

```powershell
python manage.py collectstatic --noinput
```


## Preencher o banco local do servidor

Com o ambiente virtual do projeto ativo, use as configurações normais:

```powershell
python manage.py popular_local
```

O comando preenche o banco configurado em `settings.settings` (MySQL em localhost
ou SQLite), incluindo serviços, notícias, formulários, agenda, páginas relacionadas
e links. Pode ser executado novamente sem duplicar os cadastros ou substituir
edições existentes. Não use `--settings=settings.preview` para preencher o banco
utilizado pelo seu servidor local na porta 8000.

## Prévia visual com conteúdo

Para avaliar o portal com conteúdo completo em um banco local separado:

```powershell
python manage.py migrate --settings=settings.preview
python manage.py popular_demo --settings=settings.preview
python manage.py runserver 127.0.0.1:8768 --settings=settings.preview
```

A prévia mantém o banco e os arquivos em `.preview/`, sem depender das credenciais
do ambiente principal. A carga mantém os seis serviços, duas notícias de referência,
27 PDFs nas seis categorias originais, três acessos rápidos e os links institucionais
do [portal atual](https://fazenda.pmnf.rj.gov.br/), consultado em 08/12/2026. Para
visualizar todas as áreas preenchidas, acrescenta quatro publicações de demonstração
com textos completos e quatro páginas relacionadas. O card de migração para NFS-e
continua na área de notícias e leva a `/nfs-e/`.

As notícias de referência possuem textos de orientação e links para a publicação
original. As publicações complementares identificam o autor como conteúdo de demonstração.
A agenda reproduz os registros públicos consultados para dezembro de 2026. Não são
criados prazos fictícios. A fila usa dados de exemplo somente nessa configuração.
Executar a carga novamente não duplica os cadastros nem substitui edições existentes.
O comando recusa execução quando `PORTAL_DEMO` não está habilitado.

O menu superior e os links de navegação abrem páginas próprias: `/servicos/`,
`/noticias/`, `/agenda/` e `/formularios/`. O calendário e os cartões compartilham
os mesmos componentes da página inicial. As APIs da agenda mantêm seus endereços.

As artes editoriais criadas durante a exploração visual foram preservadas em
`financas/static/images/editorial/`, com os prompts em `assets.json`.

## Visitantes e VLibras

O VLibras está disponível em todas as páginas públicas e no painel administrativo,
usando a mesma integração do projeto `natal_magico`.

As páginas públicas registram um acesso por página e por sessão do navegador.
Atualizações e parâmetros de consulta (como mês do calendário) não duplicam o
acesso. O identificador é anônimo, em um cookie de sessão `HttpOnly` e `SameSite=Lax`;
em HTTPS, o cookie também usa `Secure`. Não são armazenados IPs ou dados pessoais.

Usuários com `is_staff` ou `is_superuser` veem o contador no canto inferior
esquerdo de cada página pública e suas visitas não entram na contagem. APIs,
arquivos, erros e páginas do admin não são contabilizados.

Antes de iniciar a versão atualizada, aplique a migração do contador:

```powershell
python manage.py migrate
```

## Observações e dicas rápidas

- A configuração de envio de e-mail e chaves externas é controlada por `.envvars.yaml`.
- O projeto usa `channels` + `channels_redis` para funcionalidades em tempo real; instale e execute Redis se precisar desse recurso.
- Verifique [settings/settings.py](settings/settings.py) para valores sensíveis e comportamento (e.g., `DEBUG`, `STATIC_ROOT`, `MEDIA_ROOT`).
