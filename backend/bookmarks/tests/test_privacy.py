"""Privacy tests (SRS FR-10): nobody can reach someone else's data.

Every new private endpoint must be added to the tables below.
The EndpointListTests at the bottom fail if one is forgotten.
"""
from django.test import SimpleTestCase
from django.urls import URLResolver, get_resolver, reverse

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
}

# Private lists. They must only ever show your own data.
LIST_ENDPOINTS = [
    'bookmarks:bookmark_list',
    'bookmarks:category_list',
    'bookmarks:tag_list',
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

# The data sent when Sara tries to change one of Ali's things.
CHANGE_DATA = {
    'bookmark': {'title': 'Changed by Sara', 'url': 'https://example.com/sara'},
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
        self.alis_things = {
            'bookmark': self.make_alis_thing('bookmark'),
            'category': self.make_alis_thing('category'),
            'tag': self.make_alis_thing('tag'),
        }

    def make_alis_thing(self, kind):
        # A number in each name, because one user can't have the same name twice.
        self.made += 1
        if kind == 'bookmark':
            return make_bookmark(
                self.ali,
                title=f'{SECRET} bookmark',
                notes=f'{SECRET} notes',
                category=self.alis_category,
            )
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

    def database_copy(self, thing):
        """The thing exactly as it is in the database right now, as a dict."""
        return type(thing).objects.filter(pk=thing.pk).values().first()

    def test_guests_get_401_on_every_private_endpoint(self):
        for method, url_name, kind in OBJECT_REQUESTS:
            with self.subTest(method=method, endpoint=url_name):
                url = self.url_for(url_name, self.alis_things[kind])
                response = self.send(method, url, CHANGE_DATA[kind])
                self.assertEqual(response.status_code, 401)

        for url_name in LIST_ENDPOINTS:
            with self.subTest(endpoint=url_name):
                self.assertEqual(self.get(reverse(url_name)).status_code, 401)

    def test_sara_gets_404_and_alis_things_do_not_change(self):
        self.log_in_as(self.sara)

        for method, url_name, kind in OBJECT_REQUESTS:
            with self.subTest(method=method, endpoint=url_name):
                thing = self.alis_things[kind]
                before = self.database_copy(thing)

                response = self.send(method, self.url_for(url_name, thing), CHANGE_DATA[kind])

                self.assertEqual(response.status_code, 404)
                self.assertEqual(self.database_copy(thing), before)

    def test_the_owner_can_use_the_same_endpoints(self):
        # Proves the table is right: Sara's 404 is not just a wrong address.
        self.log_in_as(self.ali)

        for method, url_name, kind in OBJECT_REQUESTS:
            with self.subTest(method=method, endpoint=url_name):
                thing = self.make_alis_thing(kind)
                response = self.send(method, self.url_for(url_name, thing), CHANGE_DATA[kind])
                self.assertLess(response.status_code, 400)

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
        for method, url_name, kind in OBJECT_REQUESTS:
            checked.add(url_name)

        for name, view in api_url_patterns():
            needs_login = getattr(view, 'login_required', True)
            if name.startswith('bookmarks:') and needs_login:
                with self.subTest(endpoint=name):
                    self.assertIn(name, checked)
