from django import template
from django.utils.safestring import mark_safe
# from ..models import Turma, Turno
from django.db.models import Q
from datetime import date
from urllib.parse import urlsplit
import re

register = template.Library()


@register.filter
def external_service_url(value, request):
    """Relative URLs and absolute URLs on this portal stay in the current tab."""
    destination = urlsplit(value or '')
    return bool(destination.netloc and destination.netloc.lower() != request.get_host().lower())


@register.filter
def agenda_lines(value):
    return [re.sub(r'^\s*[-•]\s+', '', line).strip()
            for line in str(value or '').splitlines() if line.strip()]

