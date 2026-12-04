from django.db import migrations, models
from django.db.models import Count

from accounts.models import UserManager
from accounts.usernames import UsernameKey


def check_existing_usernames(apps, schema_editor):
    User = apps.get_model('accounts', 'User')
    users = User.objects.using(schema_editor.connection.alias).annotate(
        normalized_username=UsernameKey('username'),
    )
    collisions = users.values('normalized_username').annotate(count=Count('pk')).filter(count__gt=1)
    if collisions.exists():
        ids = list(
            users.filter(normalized_username__in=collisions.values('normalized_username'))
            .order_by('pk')
            .values_list('pk', flat=True)
        )
        raise RuntimeError(
            f'Unicode username conflicts for user IDs {ids}. '
            'Resolve the conflicting usernames before running this migration.',
        )


class Migration(migrations.Migration):
    dependencies = [('accounts', '0003_username_uniqueness_and_token_expiry')]

    operations = [
        migrations.RunPython(check_existing_usernames, migrations.RunPython.noop),
        migrations.RemoveConstraint(model_name='user', name='accounts_user_username_ci_unique'),
        migrations.AddConstraint(
            model_name='user',
            constraint=models.UniqueConstraint(
                UsernameKey('username'), name='accounts_user_username_unicode_unique',
                violation_error_message='A user with that username already exists.',
            ),
        ),
        migrations.AlterModelManagers(name='user', managers=[('objects', UserManager())]),
    ]
