from django.db import migrations
from django.db.models import F


def remove_cross_owner_label_links(apps, schema_editor):
    database = schema_editor.connection.alias
    Bookmark = apps.get_model('bookmarks', 'Bookmark')
    bookmarks = Bookmark.objects.using(database)
    bookmarks.filter(category__isnull=False).exclude(category__owner_id=F('owner_id')).update(
        category=None,
    )
    links = Bookmark.tags.through.objects.using(database)
    links.exclude(bookmark__owner_id=F('tag__owner_id')).delete()


class Migration(migrations.Migration):
    dependencies = [('bookmarks', '0002_bookmark_is_favorite')]

    operations = [migrations.RunPython(remove_cross_owner_label_links, migrations.RunPython.noop)]
