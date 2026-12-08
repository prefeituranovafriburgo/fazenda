import uuid

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('financas', '0011_alter_classe_formulario_options_and_more'),
    ]

    operations = [
        migrations.CreateModel(
            name='AcessoPagina',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('pagina', models.CharField(max_length=255, verbose_name='Página')),
                ('sessao_id', models.UUIDField(default=uuid.uuid4, verbose_name='Sessão anônima')),
                ('primeiro_acesso', models.DateTimeField(auto_now_add=True, verbose_name='Primeiro acesso')),
            ],
            options={
                'verbose_name': 'Acesso de página',
                'verbose_name_plural': 'Acessos de páginas',
                'constraints': [
                    models.UniqueConstraint(fields=('pagina', 'sessao_id'), name='unique_fazenda_page_session'),
                ],
            },
        ),
    ]
