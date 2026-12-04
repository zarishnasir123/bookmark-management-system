from django.db import migrations, models
from django.db.models import Count

from accounts.emails import DUPLICATE_EMAIL, EmailKey


def check_existing_emails(apps, schema_editor):
    User = apps.get_model('accounts', 'User')
    users = User.objects.using(schema_editor.connection.alias).annotate(
        normalized_email=EmailKey('email'),
    ).filter(normalized_email__isnull=False)
    collisions = users.values('normalized_email').annotate(count=Count('pk')).filter(count__gt=1)
    if collisions.exists():
        ids = list(
            users.filter(normalized_email__in=collisions.values('normalized_email'))
            .order_by('pk')
            .values_list('pk', flat=True)
        )
        raise RuntimeError(
            f'Duplicate emails found for user IDs {ids}. '
            'Assign distinct emails or clear optional duplicates before running this migration.',
        )


class Migration(migrations.Migration):
    dependencies = [('accounts', '0004_unicode_username_uniqueness')]

    operations = [
        migrations.RunPython(check_existing_emails, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name='user',
            constraint=models.UniqueConstraint(
                EmailKey('email'), name='accounts_user_email_unique',
                violation_error_message=DUPLICATE_EMAIL,
            ),
        ),
    ]
