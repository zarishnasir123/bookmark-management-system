from django.conf import settings
from django.core.checks import Tags, Warning, register


@register(Tags.security, deploy=True)
def check_rate_limit_backend(app_configs, **kwargs):
    if settings.RATE_LIMIT_REDIS_URL:
        return []
    return [
        Warning(
            'Rate limit counters are local to each server process.',
            hint='Set DJANGO_RATE_LIMIT_REDIS_URL to the same Redis service for all workers.',
            id='core.W001',
        ),
    ]
