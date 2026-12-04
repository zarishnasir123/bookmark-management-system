from urllib.parse import urlencode

from django.urls import reverse

from bookmarks.models import Bookmark
from core.testing import ApiTestCase

from .helpers import make_bookmark, make_category, make_tag, make_user


def list_url(**filters):
    """The bookmarks list address, with filters like ?q=login&sort=title."""
    url = reverse('bookmarks:bookmark_list')
    if filters:
        url += '?' + urlencode(filters)
    return url


def titles(response):
    found = []
    for item in response.json()['results']:
        found.append(item['title'])
    return found


class SearchTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.ali = make_user('ali')
        self.log_in_as(self.ali)

    def test_srs_test_1_login_finds_a_bookmark_by_its_notes(self):
        make_bookmark(
            self.ali,
            title='Django docs',
            url='https://docs.djangoproject.com/',
            notes='This explains Django login',
        )
        make_bookmark(self.ali, title='Python', url='https://www.python.org/', notes='Nothing here')

        response = self.get(list_url(q='login'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(titles(response), ['Django docs'])

    def test_search_looks_in_the_title_url_and_notes_in_any_case(self):
        make_bookmark(self.ali, title='LOGIN in the title')
        make_bookmark(self.ali, title='In the URL', url='https://example.com/login/')
        make_bookmark(self.ali, title='In the notes', notes='How to Login')
        make_bookmark(self.ali, title='Nowhere', url='https://example.com/')

        response = self.get(list_url(q='login'))

        self.assertEqual(titles(response), ['In the notes', 'In the URL', 'LOGIN in the title'])

    def test_srs_example_login_inside_the_django_category(self):
        django = make_category(self.ali, 'Django')
        make_bookmark(self.ali, title='Django login', url='https://example.com/a', category=django)
        make_bookmark(self.ali, title='Django forms', url='https://example.com/b', category=django)
        make_bookmark(self.ali, title='Flask login', url='https://example.com/c')

        response = self.get(list_url(q='login', category=django.pk))

        self.assertEqual(titles(response), ['Django login'])

    def test_every_word_must_match(self):
        make_bookmark(self.ali, title='Django login', url='https://example.com/')
        make_bookmark(self.ali, title='Django forms', url='https://example.com/')

        response = self.get(list_url(q='login django'))

        self.assertEqual(titles(response), ['Django login'])

    def test_a_very_long_search_is_refused(self):
        response = self.get(list_url(q='x' * 101))

        self.assertEqual(response.status_code, 400)
        self.assertIn('q', response.json()['details'])

    def test_search_only_looks_at_my_bookmarks(self):
        make_bookmark(make_user('sara'), title='Sara login')

        self.assertEqual(self.get(list_url(q='login')).json()['count'], 0)


class FilterTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.ali = make_user('ali')
        self.log_in_as(self.ali)
        self.django = make_category(self.ali, 'Django')
        python = make_category(self.ali, 'Python')
        video = make_tag(self.ali, 'video')

        make_bookmark(self.ali, title='Django video', category=self.django).tags.add(video)
        make_bookmark(self.ali, title='Django text', category=self.django)
        make_bookmark(self.ali, title='Python video', category=python).tags.add(video)

    def test_filter_by_category(self):
        response = self.get(list_url(category=self.django.pk))

        self.assertEqual(titles(response), ['Django text', 'Django video'])

    def test_filter_by_tag_name_in_any_case(self):
        response = self.get(list_url(tag='VIDEO'))

        self.assertEqual(titles(response), ['Python video', 'Django video'])

    def test_an_unknown_tag_gives_an_empty_list(self):
        response = self.get(list_url(tag='nothing'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['count'], 0)

    def test_filters_work_together(self):
        response = self.get(list_url(q='django', category=self.django.pk, tag='video'))

        self.assertEqual(titles(response), ['Django video'])

    def test_a_wrong_or_foreign_category_is_refused(self):
        saras_category = make_category(make_user('sara'), 'Django')

        for value in ['abc', 99999, saras_category.pk]:
            with self.subTest(category=value):
                response = self.get(list_url(category=value))

                self.assertEqual(response.status_code, 400)
                self.assertIn('category', response.json()['details'])


class SortTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.ali = make_user('ali')
        self.log_in_as(self.ali)
        make_bookmark(self.ali, title='banana')
        make_bookmark(self.ali, title='Apple')
        make_bookmark(self.ali, title='cherry')

    def test_newest_first_is_the_default(self):
        self.assertEqual(titles(self.get(list_url())), ['cherry', 'Apple', 'banana'])

    def test_oldest_first(self):
        self.assertEqual(titles(self.get(list_url(sort='oldest'))), ['banana', 'Apple', 'cherry'])

    def test_title_a_to_z_in_any_case(self):
        self.assertEqual(titles(self.get(list_url(sort='title'))), ['Apple', 'banana', 'cherry'])

    def test_favorites_stay_first_in_every_sort(self):
        Bookmark.objects.filter(title='cherry').update(is_favorite=True)

        for sort in ['newest', 'oldest', 'updated', 'title']:
            with self.subTest(sort=sort):
                self.assertEqual(titles(self.get(list_url(sort=sort)))[0], 'cherry')

    def test_an_unknown_sort_is_refused(self):
        response = self.get(list_url(sort='random'))

        self.assertEqual(response.status_code, 400)
        self.assertIn('sort', response.json()['details'])


class PageTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.ali = make_user('ali')
        self.log_in_as(self.ali)
        for number in range(7):
            make_bookmark(self.ali, title=f'Django {number}')

    def test_page_size_changes_the_page_length(self):
        data = self.get(list_url(page_size=6)).json()

        self.assertEqual(len(data['results']), 6)
        self.assertEqual(data['pages'], 2)

    def test_a_bad_page_size_is_refused(self):
        for value in [0, 51, 'abc']:
            with self.subTest(page_size=value):
                response = self.get(list_url(page_size=value))

                self.assertEqual(response.status_code, 400)
                self.assertIn('page_size', response.json()['details'])

    def test_the_next_link_keeps_every_filter(self):
        data = self.get(list_url(q='django', sort='title', page_size=6)).json()

        self.assertIn('q=django', data['next'])
        self.assertIn('sort=title', data['next'])
        self.assertIn('page_size=6', data['next'])
        self.assertIn('page=2', data['next'])

        second = self.get(data['next'])
        self.assertEqual(titles(second), ['Django 6'])


class SearchQueryTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.ali = make_user('ali')
        self.log_in_as(self.ali)
        self.category = make_category(self.ali, 'Django')
        self.tag = make_tag(self.ali, 'video')

    def add_bookmark(self):
        bookmark = make_bookmark(self.ali, title='Django video', category=self.category)
        bookmark.tags.add(self.tag)

    def test_filters_need_the_same_queries_for_1_or_10_bookmarks(self):
        url = list_url(q='django', category=self.category.pk, tag='video', sort='title')

        self.add_bookmark()
        with_one = self.count_queries(url)

        for _ in range(9):
            self.add_bookmark()
        with_ten = self.count_queries(url)

        self.assertEqual(with_one, with_ten)
