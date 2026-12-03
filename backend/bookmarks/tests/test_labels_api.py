from unittest.mock import patch

from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from bookmarks.forms import CategoryForm
from bookmarks.models import Bookmark, Category, Tag
from core.testing import ApiTestCase

from .helpers import make_bookmark, make_category, make_tag, make_user


def category_list_url():
    return reverse('bookmarks:category_list')


def category_url(category_id):
    return reverse('bookmarks:category_detail', args=[category_id])


def tag_list_url():
    return reverse('bookmarks:tag_list')


def tag_url(tag_id):
    return reverse('bookmarks:tag_detail', args=[tag_id])


def names(response):
    found = []
    for item in response.json()['results']:
        found.append(item['name'])
    return found


def counts(response):
    """{name: bookmark_count} for every label on the page."""
    found = {}
    for item in response.json()['results']:
        found[item['name']] = item['bookmark_count']
    return found


class CategoryApiTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.ali = make_user('ali')
        self.sara = make_user('sara')
        self.log_in_as(self.ali)

    def test_create_a_category(self):
        response = self.post(category_list_url(), {'name': 'Django'})

        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertEqual(data['name'], 'Django')
        self.assertEqual(data['bookmark_count'], 0)
        self.assertTrue(data['color'].startswith('#'))
        self.assertEqual(Category.objects.get(pk=data['id']).owner, self.ali)

    def test_an_owner_in_the_json_is_ignored(self):
        response = self.post(category_list_url(), {'name': 'Django', 'owner': self.sara.pk})

        self.assertEqual(Category.objects.get(pk=response.json()['id']).owner, self.ali)

    def test_bad_names_are_refused(self):
        for data in [{}, {'name': ''}, {'name': '   '}, {'name': 'x' * 51}]:
            with self.subTest(data=data):
                response = self.post(category_list_url(), data)

                self.assertEqual(response.status_code, 400)
                self.assertIn('name', response.json()['details'])

        self.assertEqual(Category.objects.count(), 0)

    def test_a_json_list_is_refused(self):
        response = self.post(category_list_url(), ['Django'])

        self.assertEqual(response.status_code, 400)

    def test_the_same_name_in_any_case_is_refused(self):
        make_category(self.ali, 'Django')

        response = self.post(category_list_url(), {'name': 'django'})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.json()['details']['name'], ['You already have one with this name.']
        )

    def test_two_users_can_use_the_same_name(self):
        make_category(self.sara, 'Django')

        response = self.post(category_list_url(), {'name': 'Django'})

        self.assertEqual(response.status_code, 201)

    def test_the_list_is_a_to_z_and_shows_only_mine(self):
        make_category(self.ali, 'beginner')
        make_category(self.ali, 'Django')
        make_category(self.ali, 'api')
        make_category(self.sara, 'Sara category')

        response = self.get(category_list_url())

        self.assertEqual(names(response), ['api', 'beginner', 'Django'])

    def test_the_list_counts_bookmarks(self):
        django = make_category(self.ali, 'Django')
        make_category(self.ali, 'Empty')
        make_bookmark(self.ali, category=django)
        make_bookmark(self.ali, category=django)

        response = self.get(category_list_url())

        self.assertEqual(counts(response), {'Django': 2, 'Empty': 0})

    def test_read_one_category(self):
        category = make_category(self.ali, 'Django')
        make_bookmark(self.ali, category=category)

        response = self.get(category_url(category.pk))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['name'], 'Django')
        self.assertEqual(response.json()['bookmark_count'], 1)

    def test_rename(self):
        category = make_category(self.ali, 'Djnago')

        response = self.patch(category_url(category.pk), {'name': 'Django'})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['name'], 'Django')

    def test_a_rename_can_change_only_capital_letters(self):
        category = make_category(self.ali, 'django')

        response = self.patch(category_url(category.pk), {'name': 'Django'})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['name'], 'Django')

    def test_a_rename_to_another_name_i_have_is_refused(self):
        make_category(self.ali, 'Django')
        python = make_category(self.ali, 'Python')

        response = self.patch(category_url(python.pk), {'name': 'DJANGO'})

        self.assertEqual(response.status_code, 400)
        python.refresh_from_db()
        self.assertEqual(python.name, 'Python')

    def test_patch_without_a_name_keeps_the_name(self):
        category = make_category(self.ali, 'Django')

        response = self.patch(category_url(category.pk), {})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['name'], 'Django')

    def test_deleting_a_category_keeps_its_bookmarks(self):
        # SRS Test 4, through the API.
        category = make_category(self.ali, 'Old stuff')
        bookmark = make_bookmark(self.ali, category=category)

        response = self.delete(category_url(category.pk))

        self.assertEqual(response.status_code, 204)
        bookmark_url = reverse('bookmarks:bookmark_detail', args=[bookmark.pk])
        data = self.get(bookmark_url).json()
        self.assertIsNone(data['category'])

    def test_put_is_not_allowed(self):
        category = make_category(self.ali, 'Django')

        response = self.put(category_url(category.pk), {'name': 'Python'})

        self.assertEqual(response.status_code, 405)

    def test_an_unknown_id_gives_404(self):
        response = self.get(category_url(99999))

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()['error'], 'Category not found.')


class TagApiTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.ali = make_user('ali')
        self.log_in_as(self.ali)

    def test_create_a_tag(self):
        response = self.post(tag_list_url(), {'name': 'beginner'})

        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertEqual(data['name'], 'beginner')
        self.assertEqual(data['bookmark_count'], 0)
        self.assertNotIn('color', data)
        self.assertEqual(Tag.objects.get(pk=data['id']).owner, self.ali)

    def test_the_same_name_in_any_case_is_refused(self):
        make_tag(self.ali, 'login')

        response = self.post(tag_list_url(), {'name': 'LOGIN'})

        self.assertEqual(response.status_code, 400)
        self.assertIn('name', response.json()['details'])

    def test_the_list_counts_bookmarks(self):
        login = make_tag(self.ali, 'login')
        make_tag(self.ali, 'unused')
        first = make_bookmark(self.ali)
        second = make_bookmark(self.ali)
        first.tags.add(login)
        second.tags.add(login)

        response = self.get(tag_list_url())

        self.assertEqual(counts(response), {'login': 2, 'unused': 0})

    def test_rename(self):
        tag = make_tag(self.ali, 'begginer')

        response = self.patch(tag_url(tag.pk), {'name': 'beginner'})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['name'], 'beginner')

    def test_deleting_a_tag_keeps_its_bookmarks(self):
        tag = make_tag(self.ali, 'old')
        bookmark = make_bookmark(self.ali)
        bookmark.tags.add(tag)

        response = self.delete(tag_url(tag.pk))

        self.assertEqual(response.status_code, 204)
        self.assertTrue(Bookmark.objects.filter(pk=bookmark.pk).exists())
        self.assertEqual(bookmark.tags.count(), 0)

    def test_put_is_not_allowed(self):
        tag = make_tag(self.ali, 'login')

        response = self.put(tag_url(tag.pk), {'name': 'logout'})

        self.assertEqual(response.status_code, 405)

    def test_an_unknown_id_gives_404(self):
        response = self.get(tag_url(99999))

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()['error'], 'Tag not found.')


class LabelQueryTests(ApiTestCase):
    """The bookmark counts must not cost one more query for every label."""

    def setUp(self):
        super().setUp()
        self.ali = make_user('ali')
        self.log_in_as(self.ali)

    def count_queries(self, url):
        with CaptureQueriesContext(connection) as queries:
            response = self.get(url)
        self.assertEqual(response.status_code, 200)
        return len(queries)

    def test_the_category_list_needs_the_same_queries_for_1_or_5(self):
        make_category(self.ali, 'Category 0')
        with_one = self.count_queries(category_list_url())

        for number in range(1, 5):
            category = make_category(self.ali, f'Category {number}')
            make_bookmark(self.ali, category=category)
        with_five = self.count_queries(category_list_url())

        self.assertEqual(with_one, with_five)

    def test_the_tag_list_needs_the_same_queries_for_1_or_5(self):
        make_tag(self.ali, 'tag-0')
        with_one = self.count_queries(tag_list_url())

        for number in range(1, 5):
            bookmark = make_bookmark(self.ali)
            bookmark.tags.add(make_tag(self.ali, f'tag-{number}'))
        with_five = self.count_queries(tag_list_url())

        self.assertEqual(with_one, with_five)


class SameMomentTests(ApiTestCase):
    """Two requests at the same moment can both pass the form's name check.
    The database then refuses the second one, and we must answer 400, not 500."""

    def setUp(self):
        super().setUp()
        self.ali = make_user('ali')
        self.log_in_as(self.ali)
        make_category(self.ali, 'Django')

    def skip_the_form_check(self):
        # Acts like the other request saved its name just after our check.
        return patch.object(CategoryForm, 'clean_name', lambda form: form.cleaned_data['name'])

    def test_create_gives_400_when_the_database_finds_a_duplicate(self):
        with self.skip_the_form_check():
            response = self.post(category_list_url(), {'name': 'django'})

        self.assertEqual(response.status_code, 400)
        self.assertIn('name', response.json()['details'])
        # The database still works after the error.
        self.assertEqual(Category.objects.count(), 1)

    def test_rename_gives_400_when_the_database_finds_a_duplicate(self):
        python = make_category(self.ali, 'Python')

        with self.skip_the_form_check():
            response = self.patch(category_url(python.pk), {'name': 'DJANGO'})

        self.assertEqual(response.status_code, 400)
        python.refresh_from_db()
        self.assertEqual(python.name, 'Python')
