"""Privacy tests (SRS FR-10): nobody can reach someone else's data.

Every new private endpoint must be added to the tables below.
The EndpointListTests at the bottom fail if one is forgotten.
"""
from urllib.parse import urlencode

from django.test import SimpleTestCase
from django.urls import URLResolver, get_resolver, reverse

from bookmarks.models import Bookmark, Category, Tag
from core.testing import ApiTestCase

from .helpers import make_bookmark, make_category, make_tag, make_user

# Ali's things contain this word, so a leak is easy to spot.
SECRET = 'ALI-SECRET'

# API endpoints that work without logging in. Every other one needs a token.
OPEN_ENDPOINTS = {
    'core:health',
    'accounts:register',
    'accounts:login',
    'accounts:refresh',
    'bookmarks:public_list',
    'bookmarks:public_detail',
}

# Private lists and summaries. They must only ever show your own data.
LIST_ENDPOINTS = [
    'bookmarks:bookmark_list',
    'bookmarks:category_list',
    'bookmarks:tag_list',
    'bookmarks:dashboard',
]

# Private endpoints for one thing: (method, URL name, which kind of Ali's things to try).
OBJECT_REQUESTS = [
    ('GET', 'bookmarks:bookmark_detail', 'bookmark'),
    ('PUT', 'bookmarks:bookmark_detail', 'bookmark'),
    ('PATCH', 'bookmarks:bookmark_detail', 'bookmark'),
    ('DELETE', 'bookmarks:bookmark_detail', 'bookmark'),
    ('GET', 'bookmarks:category_detail', 'category'),
    ('PATCH', 'bookmarks:category_detail', 'category'),
    ('DELETE', 'bookmarks:category_detail', 'category'),
    ('GET', 'bookmarks:tag_detail', 'tag'),
    ('PATCH', 'bookmarks:tag_detail', 'tag'),
    ('DELETE', 'bookmarks:tag_detail', 'tag'),
]

# Private endpoints that change many of your things at once: (method, URL name).
BULK_REQUESTS = [
    ('DELETE', 'bookmarks:unused_tags'),
]

# The data sent when Sara tries to change one of Ali's things.
CHANGE_DATA = {
    'bookmark': {
        'title': 'Changed by Sara',
        'url': 'https://example.com/sara',
        'tags': ['changed-by-sara'],
        'is_public': True,
    },
    'category': {'name': 'Renamed by Sara'},
    'tag': {'name': 'renamed-by-sara'},
}


def api_url_patterns():
    """Find every URL under /api/, as (full name, view function) pairs."""
    found = []

    def walk(patterns, route_so_far, namespace):
        for pattern in patterns:
            route = route_so_far + str(pattern.pattern)
            if isinstance(pattern, URLResolver):
                # An include(): look inside it too.
                walk(pattern.url_patterns, route, pattern.namespace or namespace)
            elif route.startswith('api/'):
                found.append((f'{namespace}:{pattern.name}', pattern.callback))

    walk(get_resolver().url_patterns, '', None)
    return found


class PrivacyTests(ApiTestCase):
    """Ali owns some things. Sara and guests must never reach them."""

    def setUp(self):
        super().setUp()
        self.ali = make_user('ali')
        self.sara = make_user('sara')
        self.made = 0
        self.alis_category = make_category(self.ali, f'{SECRET} category')
        self.alis_tag = make_tag(self.ali, f'{SECRET} tag')
        # Ali's 'tag' thing is on no bookmark, so it also tests "delete unused tags".
        self.alis_things = {
            'bookmark': self.make_alis_thing('bookmark'),
            'category': self.make_alis_thing('category'),
            'tag': self.make_alis_thing('tag'),
        }

    def make_alis_thing(self, kind):
        # A number in each name, because one user can't have the same name twice.
        self.made += 1
        if kind == 'bookmark':
            bookmark = make_bookmark(
                self.ali,
                title=f'{SECRET} bookmark',
                notes=f'{SECRET} notes',
                category=self.alis_category,
            )
            bookmark.tags.add(self.alis_tag)
            return bookmark
        if kind == 'category':
            return make_category(self.ali, f'{SECRET} category {self.made}')
        if kind == 'tag':
            return make_tag(self.ali, f'{SECRET} tag {self.made}')
        raise ValueError(f'Unknown kind: {kind}')

    def url_for(self, url_name, thing):
        return reverse(url_name, args=[thing.pk])

    def send(self, method, url, data):
        if method == 'GET':
            return self.get(url)
        if method == 'DELETE':
            return self.delete(url)
        if method == 'PUT':
            return self.put(url, data)
        if method == 'PATCH':
            return self.patch(url, data)
        raise ValueError(f'Unknown method: {method}')

    def alis_data(self):
        """Everything Ali owns, exactly as it is in the database right now."""
        links = Bookmark.tags.through.objects.filter(bookmark__owner=self.ali).order_by('id')
        return {
            'bookmarks': list(Bookmark.objects.owned_by(self.ali).values()),
            'categories': list(Category.objects.owned_by(self.ali).values()),
            'tags': list(Tag.objects.owned_by(self.ali).values()),
            # Which of Ali's bookmarks have which tags.
            'links': list(links.values()),
        }

    def test_guests_get_401_on_every_private_endpoint(self):
        for method, url_name, kind in OBJECT_REQUESTS:
            with self.subTest(method=method, endpoint=url_name):
                url = self.url_for(url_name, self.alis_things[kind])
                response = self.send(method, url, CHANGE_DATA[kind])
                self.assertEqual(response.status_code, 401)

        for url_name in LIST_ENDPOINTS:
            with self.subTest(endpoint=url_name):
                self.assertEqual(self.get(reverse(url_name)).status_code, 401)

        for method, url_name in BULK_REQUESTS:
            with self.subTest(method=method, endpoint=url_name):
                self.assertEqual(self.send(method, reverse(url_name), {}).status_code, 401)

    def test_sara_gets_404_and_alis_things_do_not_change(self):
        self.log_in_as(self.sara)
        before = self.alis_data()

        for method, url_name, kind in OBJECT_REQUESTS:
            with self.subTest(method=method, endpoint=url_name):
                url = self.url_for(url_name, self.alis_things[kind])
                response = self.send(method, url, CHANGE_DATA[kind])

                self.assertEqual(response.status_code, 404)
                self.assertEqual(self.alis_data(), before)

    def test_saras_bulk_requests_never_change_alis_things(self):
        self.log_in_as(self.sara)
        before = self.alis_data()

        for method, url_name in BULK_REQUESTS:
            with self.subTest(method=method, endpoint=url_name):
                response = self.send(method, reverse(url_name), {})

                self.assertLess(response.status_code, 400)
                self.assertEqual(self.alis_data(), before)

    def test_the_owner_can_use_the_same_endpoints(self):
        # Proves the tables are right: Sara's 404 is not just a wrong address.
        self.log_in_as(self.ali)

        for method, url_name, kind in OBJECT_REQUESTS:
            with self.subTest(method=method, endpoint=url_name):
                thing = self.make_alis_thing(kind)
                response = self.send(method, self.url_for(url_name, thing), CHANGE_DATA[kind])
                self.assertLess(response.status_code, 400)

        for method, url_name in BULK_REQUESTS:
            with self.subTest(method=method, endpoint=url_name):
                self.assertLess(self.send(method, reverse(url_name), {}).status_code, 400)

    def test_lists_never_show_alis_data_to_sara(self):
        self.log_in_as(self.sara)

        for url_name in LIST_ENDPOINTS:
            with self.subTest(endpoint=url_name):
                response = self.get(reverse(url_name))
                self.assertEqual(response.status_code, 200)
                self.assertNotIn(SECRET, response.content.decode())

    def test_the_bookmark_list_still_shows_saras_own_bookmarks(self):
        make_bookmark(self.sara, title='Sara own bookmark')
        self.log_in_as(self.sara)

        response = self.get(reverse('bookmarks:bookmark_list'))

        self.assertEqual(response.json()['count'], 1)
        self.assertIn('Sara own bookmark', response.content.decode())

    def test_filters_never_show_alis_bookmarks(self):
        self.log_in_as(self.sara)
        url = reverse('bookmarks:bookmark_list') + '?'

        by_category = self.get(url + urlencode({'category': self.alis_category.pk}))
        by_tag = self.get(url + urlencode({'tag': self.alis_tag.name}))
        by_search = self.get(url + urlencode({'q': SECRET}))

        self.assertEqual(by_category.status_code, 400)
        self.assertEqual(by_tag.json()['count'], 0)
        self.assertEqual(by_search.json()['count'], 0)

    def test_tag_names_never_reach_another_users_tags(self):
        self.log_in_as(self.sara)
        before = self.alis_data()

        response = self.post(
            reverse('bookmarks:bookmark_list'),
            {'title': 'Sara bookmark', 'url': 'https://example.com/', 'tags': [self.alis_tag.name]},
        )

        self.assertEqual(response.status_code, 201)
        # Sara gets a separate new tag with the same name. Ali's things stay the same.
        self.assertTrue(Tag.objects.owned_by(self.sara).filter(name=self.alis_tag.name).exists())
        self.assertEqual(self.alis_data(), before)

    def test_saras_dashboard_counts_only_saras_things(self):
        make_bookmark(self.sara, title='Sara own bookmark')
        self.log_in_as(self.sara)

        totals = self.get(reverse('bookmarks:dashboard')).json()['totals']

        self.assertEqual(totals['bookmarks'], 1)
        self.assertEqual(totals['categories'], 0)
        self.assertEqual(totals['tags'], 0)

    def test_public_pages_never_show_a_private_bookmark(self):
        bookmark = self.alis_things['bookmark']

        public_list = self.get(reverse('bookmarks:public_list'))
        public_detail = self.get(reverse('bookmarks:public_detail', args=[bookmark.pk]))

        self.assertNotIn(SECRET, public_list.content.decode())
        self.assertEqual(public_detail.status_code, 404)

    def test_a_public_bookmark_shows_only_the_allowed_fields(self):
        self.ali.email = 'ali-private@example.com'
        self.ali.save()
        bookmark = self.alis_things['bookmark']
        bookmark.is_public = True
        bookmark.save()

        response = self.get(reverse('bookmarks:public_detail', args=[bookmark.pk]))
        text = response.content.decode()

        expected = {'id', 'title', 'url', 'domain', 'notes', 'owner', 'shared_at'}
        self.assertEqual(set(response.json()), expected)
        # SRS FR-13: the email, the category, and the tags stay private.
        self.assertNotIn('ali-private@example.com', text)
        self.assertNotIn(self.alis_category.name, text)
        self.assertNotIn(self.alis_tag.name, text)

    def test_a_foreign_category_id_is_refused_on_create_and_edit(self):
        saras_bookmark = make_bookmark(self.sara)
        self.log_in_as(self.sara)

        create = self.post(
            reverse('bookmarks:bookmark_list'),
            {'title': 'Mixed up', 'url': 'https://example.com/', 'category': self.alis_category.pk},
        )
        edit = self.patch(
            reverse('bookmarks:bookmark_detail', args=[saras_bookmark.pk]),
            {'category': self.alis_category.pk},
        )

        self.assertEqual(create.status_code, 400)
        self.assertEqual(edit.status_code, 400)

    def test_the_owner_cannot_be_changed_with_patch(self):
        saras_bookmark = make_bookmark(self.sara)
        self.log_in_as(self.sara)

        self.patch(
            reverse('bookmarks:bookmark_detail', args=[saras_bookmark.pk]),
            {'owner': self.ali.pk, 'title': 'Still mine'},
        )

        saras_bookmark.refresh_from_db()
        self.assertEqual(saras_bookmark.owner, self.sara)


class EndpointListTests(SimpleTestCase):
    """Watchman tests: they fail if an endpoint is left open by mistake,
    or left out of the privacy tables above."""

    def test_every_open_api_endpoint_is_on_the_open_list(self):
        for name, view in api_url_patterns():
            is_open = not getattr(view, 'login_required', True)
            if is_open:
                with self.subTest(endpoint=name):
                    self.assertIn(name, OPEN_ENDPOINTS)

    def test_everything_on_the_open_list_is_really_open(self):
        login_needed = {}
        for name, view in api_url_patterns():
            login_needed[name] = getattr(view, 'login_required', True)

        for name in OPEN_ENDPOINTS:
            with self.subTest(endpoint=name):
                self.assertIn(name, login_needed)
                self.assertFalse(login_needed[name])

    def test_every_private_bookmarks_endpoint_is_in_the_privacy_tables(self):
        checked = set(LIST_ENDPOINTS)
        # Only the URL name is needed here. The _ parts are skipped.
        for _, url_name, _ in OBJECT_REQUESTS:
            checked.add(url_name)
        for _, url_name in BULK_REQUESTS:
            checked.add(url_name)

        for name, view in api_url_patterns():
            needs_login = getattr(view, 'login_required', True)
            if name.startswith('bookmarks:') and needs_login:
                with self.subTest(endpoint=name):
                    self.assertIn(name, checked)
