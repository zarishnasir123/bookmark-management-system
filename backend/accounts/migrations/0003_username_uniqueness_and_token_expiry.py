from django.db import migrations, models
from django.db.models import Count
from django.db.models.functions import Lower


def check_existing_usernames(apps, schema_editor):
    User = apps.get_model('accounts', 'User')
    users = User.objects.using(schema_editor.connection.alias).annotate(lower_name=Lower('username'))
    collisions = users.values('lower_name').annotate(count=Count('pk')).filter(count__gt=1)
    names = list(collisions.values_list('lower_name', flat=True))
    if names:
        ids = list(users.filter(lower_name__in=names).values_list('pk', flat=True))
        raise RuntimeError(
            f'Case-insensitive username conflicts for user IDs {ids}. '
            'Resolve the conflicting usernames before running this migration.',
        )


class Migration(migrations.Migration):
    dependencies = [('accounts', '0002_user_token_version_blacklistedtoken')]

    operations = [
        migrations.RunPython(check_existing_usernames, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name='user',
            constraint=models.UniqueConstraint(
                Lower('username'), name='accounts_user_username_ci_unique',
                violation_error_message='A user with that username already exists.',
            ),
        ),
        migrations.AlterField(
            model_name='blacklistedtoken',
            name='expires_at',
            field=models.DateTimeField(db_index=True),
        ),
    ]
