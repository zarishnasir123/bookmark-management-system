from django.urls import reverse

from bookmarks.models import Bookmark, Category, Tag
from core.testing import ApiTestCase

from .helpers import make_bookmark, make_category, make_tag, make_user

PASSWORD = 'example-Pass-2026'


def list_url():
    return reverse('bookmarks:bookmark_list')


def detail_url(bookmark_id):
    return reverse('bookmarks:bookmark_detail', args=[bookmark_id])


class CreateBookmarkTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.ali = make_user('ali')
        self.sara = make_user('sara')
        self.log_in_as(self.ali)

    def test_create_saves_a_bookmark_for_the_logged_in_user(self):
        response = self.post(list_url(), {'title': 'Django Login', 'url': 'https://docs.djangoproject.com/'})

        self.assertEqual(response.status_code, 201)
        bookmark = Bookmark.objects.get(pk=response.json()['id'])
        self.assertEqual(bookmark.owner, self.ali)
        self.assertEqual(response.json()['domain'], 'docs.djangoproject.com')

    def test_an_owner_in_the_json_is_ignored(self):
        data = {'title': 'Trick', 'url': 'https://example.com/', 'owner': self.sara.pk}

        response = self.post(list_url(), data)

        bookmark = Bookmark.objects.get(pk=response.json()['id'])
        self.assertEqual(bookmark.owner, self.ali)

    def test_an_empty_title_is_refused_and_nothing_is_saved(self):
        response = self.post(list_url(), {'title': '', 'url': 'https://example.com/'})

        self.assertEqual(response.status_code, 400)
        self.assertIn('title', response.json()['details'])
        self.assertEqual(Bookmark.objects.count(), 0)

    def test_bad_urls_are_refused_and_nothing_is_saved(self):
        for url in ['not a url', 'ftp://example.com/file.txt', 'javascript:alert(1)']:
            with self.subTest(url=url):
                response = self.post(list_url(), {'title': 'Bad link', 'url': url})

                self.assertEqual(response.status_code, 400)
                self.assertIn('url', response.json()['details'])

        self.assertEqual(Bookmark.objects.count(), 0)

    def test_a_category_must_be_your_own(self):
        saras_category = make_category(self.sara, 'Django')
        data = {'title': 'Mixed up', 'url': 'https://example.com/', 'category': saras_category.pk}

        response = self.post(list_url(), data)

        self.assertEqual(response.status_code, 400)
        self.assertIn('category', response.json()['details'])

    def test_your_own_category_works(self):
        my_category = make_category(self.ali, 'Django')
        data = {'title': 'Fine', 'url': 'https://example.com/', 'category': my_category.pk}

        response = self.post(list_url(), data)

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()['category']['name'], 'Django')

    def test_new_bookmarks_are_not_favorites(self):
        response = self.post(list_url(), {'title': 'New', 'url': 'https://example.com/'})

        self.assertFalse(response.json()['is_favorite'])

    def test_errors_name_only_the_wrong_fields(self):
        # General rule 5: the frontend keeps the good values and marks only these fields.
        data = {'title': '', 'url': 'https://example.com/', 'notes': 'Keep me'}

        response = self.post(list_url(), data)

        self.assertEqual(list(response.json()['details']), ['title'])

    def test_notes_have_a_length_limit(self):
        url = 'https://example.com/'

        too_long = self.post(list_url(), {'title': 'Long', 'url': url, 'notes': 'x' * 5001})
        longest = self.post(list_url(), {'title': 'Longest', 'url': url, 'notes': 'x' * 5000})

        self.assertEqual(too_long.status_code, 400)
        self.assertIn('notes', too_long.json()['details'])
        self.assertEqual(longest.status_code, 201)


class AlreadySavedTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.ali = make_user('ali')
        self.log_in_as(self.ali)

    def save_link(self, url):
        return self.post(list_url(), {'title': 'A link', 'url': url})

    def test_a_new_link_is_not_already_saved(self):
        response = self.save_link('https://example.com/page')

        self.assertFalse(response.json()['already_saved'])

    def test_the_same_link_again_warns_but_still_saves(self):
        make_bookmark(self.ali, url='https://example.com/page')

        response = self.save_link('https://example.com/page')

        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.json()['already_saved'])
        self.assertEqual(Bookmark.objects.owned_by(self.ali).count(), 2)

    def test_a_slash_at_the_end_still_counts_as_the_same_link(self):
        make_bookmark(self.ali, url='https://example.com/page')

        response = self.save_link('https://example.com/page/')

        self.assertTrue(response.json()['already_saved'])

    def test_another_users_copy_does_not_count(self):
        make_bookmark(make_user('sara'), url='https://example.com/page')

        response = self.save_link('https://example.com/page')

        self.assertFalse(response.json()['already_saved'])


class BookmarkListTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.ali = make_user('ali')
        self.log_in_as(self.ali)

    def titles(self, response):
        titles = []
        for item in response.json()['results']:
            titles.append(item['title'])
        return titles

    def test_the_list_shows_only_my_bookmarks(self):
        make_bookmark(self.ali, title='Mine')
        make_bookmark(make_user('sara'), title='Not mine')

        self.assertEqual(self.titles(self.get(list_url())), ['Mine'])

    def test_the_newest_come_first(self):
        make_bookmark(self.ali, title='Older')
        make_bookmark(self.ali, title='Newer')

        self.assertEqual(self.titles(self.get(list_url())), ['Newer', 'Older'])

    def test_favorites_come_before_newer_bookmarks(self):
        make_bookmark(self.ali, title='Old favorite', is_favorite=True)
        make_bookmark(self.ali, title='New')

        self.assertEqual(self.titles(self.get(list_url())), ['Old favorite', 'New'])

    def test_ten_per_page_with_links_between_pages(self):
        for number in range(11):
            make_bookmark(self.ali, title=f'Bookmark {number}')

        first = self.get(list_url()).json()
        self.assertEqual(first['count'], 11)
        self.assertEqual(first['pages'], 2)
        self.assertEqual(len(first['results']), 10)
        self.assertIsNone(first['previous'])
        self.assertTrue(first['next'].endswith('?page=2'))

        second = self.get(first['next']).json()
        self.assertEqual(len(second['results']), 1)
        self.assertIsNotNone(second['previous'])

    def test_an_empty_list(self):
        data = self.get(list_url()).json()

        self.assertEqual(data['count'], 0)
        self.assertEqual(data['results'], [])

    def test_a_strange_page_number_still_gives_a_page(self):
        make_bookmark(self.ali)

        response = self.get(list_url() + '?page=abc')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['page'], 1)


class BookmarkDetailTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.ali = make_user('ali')
        self.log_in_as(self.ali)
        self.category = make_category(self.ali, 'Django')
        self.bookmark = make_bookmark(
            self.ali, title='Old title', notes='My notes', category=self.category
        )

    def test_read_one_bookmark(self):
        response = self.get(detail_url(self.bookmark.pk))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['title'], 'Old title')

    def test_patch_changes_only_the_fields_sent(self):
        response = self.patch(detail_url(self.bookmark.pk), {'title': 'New title'})
        self.assertEqual(response.status_code, 200)

        # Read it again, like SRS Test 3.
        data = self.get(detail_url(self.bookmark.pk)).json()
        self.assertEqual(data['title'], 'New title')
        self.assertEqual(data['notes'], 'My notes')
        self.assertEqual(data['category']['name'], 'Django')

    def test_srs_test_3_a_new_title_and_new_notes_show_when_reopened(self):
        self.patch(detail_url(self.bookmark.pk), {'title': 'New title', 'notes': 'New notes'})

        data = self.get(detail_url(self.bookmark.pk)).json()

        self.assertEqual(data['title'], 'New title')
        self.assertEqual(data['notes'], 'New notes')

    def test_deleting_a_bookmark_keeps_its_category_and_tags(self):
        # General rule 6, through the API.
        tag = make_tag(self.ali, 'login')
        self.bookmark.tags.add(tag)

        self.delete(detail_url(self.bookmark.pk))

        self.assertTrue(Category.objects.filter(pk=self.category.pk).exists())
        self.assertTrue(Tag.objects.filter(pk=tag.pk).exists())

    def test_patch_can_mark_a_favorite(self):
        response = self.patch(detail_url(self.bookmark.pk), {'is_favorite': True})

        self.assertTrue(response.json()['is_favorite'])

    def test_put_replaces_everything(self):
        data = {'title': 'Only a title', 'url': 'https://example.com/'}

        response = self.put(detail_url(self.bookmark.pk), data)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['notes'], '')
        self.assertIsNone(response.json()['category'])

    def test_put_without_a_title_is_refused(self):
        response = self.put(detail_url(self.bookmark.pk), {'url': 'https://example.com/'})

        self.assertEqual(response.status_code, 400)

    def test_an_edit_follows_the_same_url_rules(self):
        response = self.patch(detail_url(self.bookmark.pk), {'url': 'ftp://example.com/'})

        self.assertEqual(response.status_code, 400)

    def test_delete_removes_the_bookmark(self):
        response = self.delete(detail_url(self.bookmark.pk))

        self.assertEqual(response.status_code, 204)
        self.assertFalse(Bookmark.objects.filter(pk=self.bookmark.pk).exists())

    def test_reading_never_deletes(self):
        self.get(detail_url(self.bookmark.pk))
        self.get(detail_url(self.bookmark.pk))

        self.assertTrue(Bookmark.objects.filter(pk=self.bookmark.pk).exists())

    def test_an_unknown_id_gives_404(self):
        response = self.get(detail_url(99999))

        self.assertEqual(response.status_code, 404)


class LoginAgainTests(ApiTestCase):
    def api_log_in(self):
        self.token = None
        data = {'username': 'ali', 'password': PASSWORD}
        tokens = self.post(reverse('accounts:login'), data).json()
        self.token = tokens['access']
        return tokens

    def test_bookmarks_stay_after_logging_out_and_in(self):
        make_user('ali', password=PASSWORD)
        tokens = self.api_log_in()
        self.post(list_url(), {'title': 'Keep me', 'url': 'https://example.com/'})

        self.post(reverse('accounts:logout'), {'refresh': tokens['refresh']})
        self.api_log_in()

        self.assertEqual(self.get(list_url()).json()['count'], 1)
