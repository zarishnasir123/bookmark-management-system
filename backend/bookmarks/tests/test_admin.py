from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from accounts.tokens import blacklist, make_tokens

from .helpers import make_bookmark, make_category, make_tag, make_user


class AdminPagesTests(TestCase):
    """The administrator (SRS: the third kind of user) works in the Django admin."""

    def setUp(self):
        admin_user = get_user_model().objects.create_superuser('admin', password=None)
        self.client.force_login(admin_user)

        ali = make_user('ali')
        self.category = make_category(ali, 'Django')
        self.tag = make_tag(ali, 'login')
        self.bookmark = make_bookmark(ali, category=self.category)
        self.bookmark.tags.add(self.tag)
        blacklist(make_tokens(ali)['refresh'])

    def test_every_admin_list_opens(self):
        lists = [
            'bookmarks_bookmark',
            'bookmarks_category',
            'bookmarks_tag',
            'accounts_user',
            'accounts_blacklistedtoken',
        ]
        for name in lists:
            with self.subTest(page=name):
                response = self.client.get(reverse(f'admin:{name}_changelist'))

                self.assertEqual(response.status_code, 200)

    def test_every_bookmarks_edit_page_opens(self):
        pages = [
            ('bookmarks_bookmark', self.bookmark),
            ('bookmarks_category', self.category),
            ('bookmarks_tag', self.tag),
        ]
        for name, thing in pages:
            with self.subTest(page=name):
                response = self.client.get(reverse(f'admin:{name}_change', args=[thing.pk]))

                self.assertEqual(response.status_code, 200)
                self.assertContains(response, str(thing))
