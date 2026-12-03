from urllib.parse import urlencode

from django.urls import reverse

from core.testing import ApiTestCase

from .helpers import make_bookmark, make_user


def detail_url(bookmark_id):
    return reverse('bookmarks:bookmark_detail', args=[bookmark_id])


def public_list_url(**filters):
    url = reverse('bookmarks:public_list')
    if filters:
        url += '?' + urlencode(filters)
    return url


def public_url(bookmark_id):
    return reverse('bookmarks:public_detail', args=[bookmark_id])


def titles(response):
    found = []
    for item in response.json()['results']:
        found.append(item['title'])
    return found


class MakePublicTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.ali = make_user('ali')
        self.log_in_as(self.ali)

    def test_new_bookmarks_are_private(self):
        response = self.post(reverse('bookmarks:bookmark_list'), {'title': 'New', 'url': 'https://example.com/'})

        self.assertFalse(response.json()['is_public'])
        self.assertIsNone(response.json()['shared_at'])

    def test_making_a_bookmark_public_fills_shared_at(self):
        bookmark = make_bookmark(self.ali)

        response = self.patch(detail_url(bookmark.pk), {'is_public': True})

        self.assertTrue(response.json()['is_public'])
        self.assertIsNotNone(response.json()['shared_at'])

    def test_making_it_private_again_empties_shared_at(self):
        bookmark = make_bookmark(self.ali, is_public=True)

        response = self.patch(detail_url(bookmark.pk), {'is_public': False})

        self.assertFalse(response.json()['is_public'])
        self.assertIsNone(response.json()['shared_at'])

    def test_put_without_is_public_makes_it_private(self):
        bookmark = make_bookmark(self.ali, is_public=True)

        response = self.put(detail_url(bookmark.pk), {'title': 'Only a title', 'url': 'https://example.com/'})

        self.assertFalse(response.json()['is_public'])

    def test_only_true_or_false_is_accepted(self):
        bookmark = make_bookmark(self.ali)

        for value in ['0', 'false', 'no', 1, 'yes', 'true']:
            with self.subTest(is_public=value):
                response = self.patch(detail_url(bookmark.pk), {'is_public': value})

                self.assertEqual(response.status_code, 400)
                self.assertIn('is_public', response.json()['details'])

        bookmark.refresh_from_db()
        self.assertFalse(bookmark.is_public)


class SrsTest6Tests(ApiTestCase):
    """SRS Test 6: make a bookmark public, open it logged out, then make it private again."""

    def test_a_guest_can_read_it_only_while_it_is_public(self):
        ali = make_user('ali')
        bookmark = make_bookmark(ali, title='Shared link')
        self.log_in_as(ali)

        self.patch(detail_url(bookmark.pk), {'is_public': True})
        self.token = None
        while_public = self.get(public_url(bookmark.pk))

        self.log_in_as(ali)
        self.patch(detail_url(bookmark.pk), {'is_public': False})
        self.token = None
        after_private = self.get(public_url(bookmark.pk))

        self.assertEqual(while_public.status_code, 200)
        self.assertEqual(while_public.json()['title'], 'Shared link')
        self.assertEqual(after_private.status_code, 404)


class PublicDetailTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.ali = make_user('ali')
        self.bookmark = make_bookmark(
            self.ali, title='Shared link', notes='Shared notes', is_public=True
        )

    def test_a_guest_sees_the_allowed_fields(self):
        data = self.get(public_url(self.bookmark.pk)).json()

        self.assertEqual(data['title'], 'Shared link')
        self.assertEqual(data['notes'], 'Shared notes')
        self.assertEqual(data['owner'], 'ali')
        self.assertEqual(data['domain'], 'docs.djangoproject.com')
        self.assertIsNotNone(data['shared_at'])

    def test_logged_in_users_can_read_it_too(self):
        self.log_in_as(make_user('sara'))

        self.assertEqual(self.get(public_url(self.bookmark.pk)).status_code, 200)

    def test_a_broken_token_does_not_block_a_public_page(self):
        self.token = 'not-a-real-token'

        self.assertEqual(self.get(public_url(self.bookmark.pk)).status_code, 200)

    def test_public_pages_give_no_rights_to_change_or_delete(self):
        url = public_url(self.bookmark.pk)
        self.log_in_as(self.ali)

        answers = [
            self.post(url, {'title': 'Changed'}),
            self.put(url, {'title': 'Changed'}),
            self.patch(url, {'title': 'Changed'}),
            self.delete(url),
        ]

        for response in answers:
            self.assertEqual(response.status_code, 405)
        self.bookmark.refresh_from_db()
        self.assertEqual(self.bookmark.title, 'Shared link')

    def test_an_unknown_id_gives_404(self):
        self.assertEqual(self.get(public_url(99999)).status_code, 404)


class PublicListTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        ali = make_user('ali')
        sara = make_user('sara')
        # Saved first, but still private.
        self.oldest = make_bookmark(ali, title='Old but shared last')
        make_bookmark(ali, title='Django login', is_public=True)
        make_bookmark(sara, title='CSS grid', notes='About layout', is_public=True)

    def test_only_public_bookmarks_of_every_user_newest_shared_first(self):
        response = self.get(public_list_url())

        self.assertEqual(response.status_code, 200)
        self.assertEqual(titles(response), ['CSS grid', 'Django login'])

    def test_shared_at_decides_the_order_not_created_at(self):
        # The oldest bookmark is made public last, so it is the most recently shared.
        self.oldest.is_public = True
        self.oldest.save()

        self.assertEqual(titles(self.get(public_list_url()))[0], 'Old but shared last')

    def test_search_and_sort(self):
        self.assertEqual(titles(self.get(public_list_url(q='layout'))), ['CSS grid'])
        self.assertEqual(titles(self.get(public_list_url(sort='title'))), ['CSS grid', 'Django login'])
        self.assertEqual(titles(self.get(public_list_url(sort='oldest'))), ['Django login', 'CSS grid'])

    def test_bad_values_are_refused(self):
        for filters in [{'sort': 'random'}, {'page_size': 0}, {'q': 'x' * 101}]:
            with self.subTest(filters=filters):
                self.assertEqual(self.get(public_list_url(**filters)).status_code, 400)

    def test_the_list_needs_the_same_queries_for_2_or_10_bookmarks(self):
        with_two = self.count_queries(public_list_url())

        for number in range(8):
            make_bookmark(make_user(f'user{number}'), is_public=True)
        with_ten = self.count_queries(public_list_url())

        self.assertEqual(with_two, with_ten)


class PublicRateLimitTests(ApiTestCase):
    def test_one_address_gets_60_public_requests_a_minute(self):
        bookmark = make_bookmark(make_user('ali'), is_public=True)

        # The list and the detail page share one count of 60.
        for _ in range(30):
            self.assertEqual(self.get(public_list_url()).status_code, 200)
            self.assertEqual(self.get(public_url(bookmark.pk)).status_code, 200)

        response = self.get(public_list_url())

        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.json()['error'], 'Too many requests. Wait a minute and try again.')
        self.assertEqual(self.get(public_url(bookmark.pk)).status_code, 429)


class VisibilityFilterTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.ali = make_user('ali')
        self.log_in_as(self.ali)
        make_bookmark(self.ali, title='Private one')
        make_bookmark(self.ali, title='Public one', is_public=True)

    def list_titles(self, visibility):
        url = reverse('bookmarks:bookmark_list') + '?' + urlencode({'visibility': visibility})
        return titles(self.get(url))

    def test_each_visibility(self):
        self.assertEqual(self.list_titles('private'), ['Private one'])
        self.assertEqual(self.list_titles('public'), ['Public one'])
        self.assertEqual(self.list_titles('all'), ['Public one', 'Private one'])

    def test_a_wrong_visibility_is_refused(self):
        url = reverse('bookmarks:bookmark_list') + '?visibility=secret'

        response = self.get(url)

        self.assertEqual(response.status_code, 400)
        self.assertIn('visibility', response.json()['details'])

    def test_the_public_count_matches_the_dashboard(self):
        totals = self.get(reverse('bookmarks:dashboard')).json()['totals']

        self.assertEqual(totals['public'], len(self.list_titles('public')))
        self.assertEqual(totals['private'], len(self.list_titles('private')))
