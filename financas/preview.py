"""Respostas locais para demonstrar a fila sem acessar o sistema de produção."""
from django.shortcuts import render
from django.utils.deprecation import MiddlewareMixin


class PreviewQueueMiddleware(MiddlewareMixin):
    def process_view(self, request, view_func, view_args, view_kwargs):
        match = request.resolver_match
        if not match or match.view_name != 'financas:acompanhar_senha':
            return None
        allowed = {'AGUARDANDO', 'CHAMADA', 'ATENDENDO', 'CONCLUIDO', 'NAO_COMPARECEU', 'CANCELADA'}
        status = request.GET.get('estado', 'AGUARDANDO')
        if status not in allowed:
            status = 'AGUARDANDO'
        number = view_kwargs['senha_id']
        return render(request, 'financas/acompanhar_senha.html', {
            'dados': {
                'numero': f'A{number:03d}', 'botao_nome': 'Atendimento ao contribuinte',
                'status': status, 'senhas_na_frente': 3,
                'ultima_chamada_numero': f'A{max(0, number - 4):03d}',
                'ultima_chamada_guiche': '2',
            },
        })
