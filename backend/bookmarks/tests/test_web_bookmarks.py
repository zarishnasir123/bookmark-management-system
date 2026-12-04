from html import escape
from urllib.parse import urlencode

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import Client, TestCase
from django.urls import reverse

from bookmarks.models import Bookmark, Category, Tag

User = get_user_model()


class BrowserBookmarkTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(username='reader', email='private@example.com')
        cls.other = User.objects.create_user(username='other')
        cls.category = Category.objects.create(owner=cls.owner, name='Reference')
        cls.tag = Tag.objects.create(owner=cls.owner, name='Python & Django')
        cls.other_category = Category.objects.create(owner=cls.other, name='Other category')
        cls.other_tag = Tag.objects.create(owner=cls.other, name='Other tag')

    def setUp(self):
        cache.clear()
        self.client.force_login(self.owner)

    def make_bookmark(self, **fields):
        return Bookmark.objects.create(**{
            'owner': self.owner, 'title': 'Django forms', 'url': 'https://example.com/forms',
            'notes': 'A searchable reference', 'category': self.category, **fields,
        })

    def test_create_edit_and_confirmed_delete_are_csrf_protected(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.owner)
        create = reverse('site:bookmark_create')
        self.assertContains(client.get(create), escape(self.tag.name))
        csrf = client.cookies['csrftoken'].value
        headers = {'X-CSRFToken': csrf}
        payload = {'title': 'Django', 'url': 'https://example.com', 'category': self.category.pk,
                   'tags': [self.tag.pk, self.tag.pk]}
        self.assertEqual(client.post(create, payload).status_code, 403)
        self.assertContains(client.post(create, {**payload, 'url': 'mailto:example@example.com'},
                                        headers=headers), 'Enter a valid URL')
        self.assertFalse(Bookmark.objects.exists())
        response = client.post(create, payload, headers=headers)
        bookmark = Bookmark.objects.get(owner=self.owner)
        detail = reverse('site:bookmark_detail', args=[bookmark.pk])
        self.assertRedirects(response, detail)
        self.assertContains(client.get(detail), escape(self.tag.name))
        self.assertEqual(list(bookmark.tags.all()), [self.tag])
        self.assertFalse(bookmark.is_public)

        edit = reverse('site:bookmark_edit', args=[bookmark.pk])
        response = client.post(edit, {**payload, 'title': 'Updated', 'tags': []}, headers=headers)
        self.assertRedirects(response, detail)
        bookmark.refresh_from_db()
        self.assertEqual(bookmark.title, 'Updated')
        self.assertFalse(bookmark.tags.exists())

        delete = reverse('site:bookmark_delete', args=[bookmark.pk])
        self.assertContains(client.get(delete), 'Cancel')
        self.assertEqual(client.post(delete, {'confirm': 'yes'}).status_code, 403)
        self.assertEqual(client.post(delete, headers=headers).status_code, 400)
        self.assertTrue(Bookmark.objects.filter(pk=bookmark.pk).exists())
        self.assertRedirects(client.post(delete, {'confirm': 'yes'}, headers=headers),
                             reverse('site:bookmarks'))
        self.assertFalse(Bookmark.objects.filter(pk=bookmark.pk).exists())
        self.assertTrue(Category.objects.filter(pk=self.category.pk).exists())
        self.assertTrue(Tag.objects.filter(pk=self.tag.pk).exists())

    def test_private_object_lookups_and_form_choices_restrict_ownership(self):
        foreign = self.make_bookmark(owner=self.other, category=self.other_category)
        for name, pk in [
            ('bookmark_detail', foreign.pk), ('bookmark_edit', foreign.pk),
            ('bookmark_delete', foreign.pk), ('category_edit', self.other_category.pk),
            ('category_delete', self.other_category.pk), ('tag_edit', self.other_tag.pk),
            ('tag_delete', self.other_tag.pk),
        ]:
            with self.subTest(name=name):
                url = reverse(f'site:{name}', args=[pk])
                self.assertEqual(self.client.get(url).status_code, 404)
                if name != 'bookmark_detail':
                    self.assertEqual(self.client.post(url, {'confirm': 'yes'}).status_code, 404)

        payload = {'title': 'Bad relationship', 'url': 'https://example.com',
                   'category': self.other_category.pk, 'tags': [self.other_tag.pk]}
        response = self.client.post(reverse('site:bookmark_create'), payload)
        self.assertIn('category', response.context['form'].errors)
        self.assertIn('tags', response.context['form'].errors)
        self.assertEqual(Bookmark.objects.count(), 1)

    def test_manage_labels_and_keep_bookmarks(self):
        bookmark = self.make_bookmark()
        bookmark.tags.add(self.tag)
        for plural, model, label in [
            ('categories', Category, self.category), ('tags', Tag, self.tag),
        ]:
            with self.subTest(plural=plural):
                kind = model._meta.model_name
                url = reverse(f'site:{plural}')
                self.assertContains(self.client.get(url), escape(label.name))
                self.assertContains(self.client.post(url, {'name': f'  {label.name.lower()}  '}),
                                    'You already have one with this name.')
                self.assertRedirects(self.client.post(url, {'name': 'New label'}), url)
                edit = reverse(f'site:{kind}_edit', args=[label.pk])
                self.assertRedirects(self.client.post(edit, {'name': 'Updated label'}), url)
                label.refresh_from_db()
                self.assertEqual(label.name, 'Updated label')
                delete = reverse(f'site:{kind}_delete', args=[label.pk])
                self.assertRedirects(self.client.post(delete, {'confirm': 'yes'}), url)
        bookmark.refresh_from_db()
        self.assertIsNone(bookmark.category)
        self.assertFalse(bookmark.tags.exists())

    def test_owner_dashboard_combined_search_and_pagination(self):
        for index in range(7):
            bookmark = self.make_bookmark(title=f'Example {index}', url=f'https://example.com/{index}')
            bookmark.tags.add(self.tag)
        self.make_bookmark(title='Foreign result', owner=self.other, category=self.other_category)
        self.make_bookmark(title='Wrong visibility', is_public=True).tags.add(self.tag)

        # The oldest item becomes the most recently updated.
        oldest = Bookmark.objects.get(title='Example 0')
        oldest.save()
        dashboard = self.client.get(reverse('site:dashboard'))
        self.assertEqual(dashboard.context['totals']['bookmarks'], 8)
        self.assertEqual(dashboard.context['totals']['categories'], 1)
        self.assertEqual(dashboard.context['totals']['tags'], 1)
        self.assertNotContains(dashboard, 'Foreign result')

        params = {'q': 'SEARCHABLE', 'category': self.category.pk, 'tag': self.tag.name,
                  'visibility': 'private', 'sort': 'updated'}
        url = reverse('site:bookmarks')
        response = self.client.get(url, params)
        page = response.context['page_obj']
        self.assertEqual(page.object_list[0], oldest)
        self.assertEqual(len(page), 6)
        self.assertContains(response, escape('?' + urlencode({**params, 'page': 2})))
        self.assertNotContains(response, 'Wrong visibility')
        self.assertEqual(len(self.client.get(url, {**params, 'page': 999}).context['page_obj']), 1)
        self.assertEqual(self.client.get(url, {**params, 'page': 'bad'}).context['page_obj'].number, 1)

    def test_public_pages_escape_notes_and_stop_serving_unshared_bookmarks(self):
        bookmark = self.make_bookmark(notes='<strong>Escaped notes</strong>')
        bookmark.tags.add(self.tag)
        guest = Client()
        public = reverse('site:public_detail', args=[bookmark.pk])
        explore = reverse('site:explore')
        self.assertEqual(guest.get(public).status_code, 404)
        self.assertNotContains(guest.get(explore), bookmark.title)

        edit = reverse('site:bookmark_edit', args=[bookmark.pk])
        payload = {'title': bookmark.title, 'url': bookmark.url, 'notes': bookmark.notes,
                   'category': self.category.pk, 'tags': [self.tag.pk]}
        self.client.post(edit, {**payload, 'is_public': 'on'})
        response = guest.get(public)
        self.assertContains(response, self.owner.username)
        self.assertContains(response, escape(bookmark.notes))
        self.assertNotContains(response, self.owner.email)
        self.assertNotContains(response, self.category.name)
        self.assertNotContains(response, escape(self.tag.name))
        self.assertIn('no-store', response.headers['Cache-Control'])
        self.assertContains(guest.get(explore), bookmark.title)
        self.assertEqual(guest.post(public).status_code, 405)

        self.client.post(edit, payload)
        self.assertEqual(guest.get(public).status_code, 404)
        self.assertNotContains(guest.get(explore), bookmark.title)
