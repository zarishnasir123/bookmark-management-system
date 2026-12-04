from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import BlacklistedToken

BATCH_SIZE = 500


class Command(BaseCommand):
    help = 'Remove expired token revocations. Run this command periodically.'

    def handle(self, *args, **options):
        expired = BlacklistedToken.objects.filter(expires_at__lte=timezone.now())
        deleted = 0
        while ids := list(expired.order_by('expires_at').values_list('pk', flat=True)[:BATCH_SIZE]):
            count, _ = expired.filter(pk__in=ids).delete()
            deleted += count
        self.stdout.write(f'Removed {deleted} expired token revocations.')
