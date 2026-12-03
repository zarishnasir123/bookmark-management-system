from unittest.mock import patch

from django.urls import reverse

from bookmarks.models import Bookmark, Tag
from core.testing import ApiTestCase

from .helpers import make_bookmark, make_category, make_tag, make_user


def list_url():
    return reverse('bookmarks:bookmark_list')


def detail_url(bookmark_id):
    return reverse('bookmarks:bookmark_detail', args=[bookmark_id])


def tag_names_of(user):
    """All of this user's tag names, from the database."""
    names = []
    for tag in Tag.objects.owned_by(user).order_by('name'):
        names.append(tag.name)
    return names


class SaveTagsTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.ali = make_user('ali')
        self.log_in_as(self.ali)

    def save(self, tags):
        data = {'title': 'Tagged', 'url': 'https://example.com/', 'tags': tags}
        return self.post(list_url(), data)

    def test_tags_are_saved_and_shown_a_to_z(self):
        response = self.save(['reference', 'Authentication'])

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()['tags'], ['Authentication', 'reference'])
        self.assertEqual(tag_names_of(self.ali), ['Authentication', 'reference'])

    def test_names_are_cleaned(self):
        response = self.save([' beginner ', '', '   ', 'Django', 'django', 'DJANGO'])

        self.assertEqual(response.json()['tags'], ['beginner', 'Django'])

    def test_an_existing_tag_is_used_in_any_case(self):
        reference = make_tag(self.ali, 'reference')

        response = self.save(['REFERENCE'])

        self.assertEqual(response.json()['tags'], ['reference'])
        self.assertEqual(Tag.objects.owned_by(self.ali).count(), 1)
        self.assertEqual(reference.bookmarks.count(), 1)

    def test_no_tags_is_fine(self):
        response = self.post(list_url(), {'title': 'No tags', 'url': 'https://example.com/'})

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()['tags'], [])

    def test_bad_tags_are_refused_and_nothing_is_saved(self):
        eleven = []
        for number in range(11):
            eleven.append(f'tag-{number}')

        for tags in ['django, login', {'name': 'django'}, [1, 2], [None], ['x' * 51], eleven]:
            with self.subTest(tags=tags):
                response = self.save(tags)

                self.assertEqual(response.status_code, 400)
                self.assertIn('tags', response.json()['details'])

        self.assertEqual(Bookmark.objects.count(), 0)
        self.assertEqual(Tag.objects.count(), 0)

    def test_the_limits_themselves_are_allowed(self):
        ten = ['x' * 50]
        for number in range(9):
            ten.append(f'tag-{number}')

        response = self.save(ten)

        self.assertEqual(response.status_code, 201)
        self.assertEqual(len(response.json()['tags']), 10)

    def test_bookmark_and_tags_are_saved_together(self):
        # If saving the tags fails, the bookmark must not stay saved without them.
        with patch('bookmarks.views.find_or_make_tags', side_effect=RuntimeError('tags failed')):
            # assertLogs keeps the expected error message out of the test output.
            with self.assertLogs('django.request', level='ERROR'):
                with self.assertRaises(RuntimeError):
                    self.save(['django'])

        self.assertEqual(Bookmark.objects.count(), 0)


class ChangeTagsTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.ali = make_user('ali')
        self.log_in_as(self.ali)
        self.bookmark = make_bookmark(self.ali)
        self.bookmark.tags.add(make_tag(self.ali, 'django'), make_tag(self.ali, 'login'))

    def test_patch_without_tags_keeps_them(self):
        response = self.patch(detail_url(self.bookmark.pk), {'title': 'New title'})

        self.assertEqual(response.json()['tags'], ['django', 'login'])

    def test_patch_with_tags_replaces_them(self):
        response = self.patch(detail_url(self.bookmark.pk), {'tags': ['login', 'video']})

        self.assertEqual(response.json()['tags'], ['login', 'video'])
        # Read it again, like SRS Test 3.
        self.assertEqual(self.get(detail_url(self.bookmark.pk)).json()['tags'], ['login', 'video'])

    def test_an_empty_list_removes_every_tag(self):
        response = self.patch(detail_url(self.bookmark.pk), {'tags': []})

        self.assertEqual(response.json()['tags'], [])

    def test_put_without_tags_removes_them(self):
        data = {'title': 'Only a title', 'url': 'https://example.com/'}

        response = self.put(detail_url(self.bookmark.pk), data)

        self.assertEqual(response.json()['tags'], [])

    def test_a_removed_tag_still_exists(self):
        self.patch(detail_url(self.bookmark.pk), {'tags': ['django']})

        self.assertEqual(tag_names_of(self.ali), ['django', 'login'])

    def test_a_bad_edit_changes_nothing(self):
        response = self.patch(detail_url(self.bookmark.pk), {'title': '', 'tags': ['new-tag']})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.get(detail_url(self.bookmark.pk)).json()['tags'], ['django', 'login'])
        self.assertEqual(tag_names_of(self.ali), ['django', 'login'])

    def test_the_tags_list_counts_bookmarks_saved_with_tags(self):
        self.post(list_url(), {'title': 'Second', 'url': 'https://example.com/2', 'tags': ['DJANGO']})

        counts = {}
        for item in self.get(reverse('bookmarks:tag_list')).json()['results']:
            counts[item['name']] = item['bookmark_count']

        self.assertEqual(counts, {'django': 2, 'login': 1})


class TagQueryTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.ali = make_user('ali')
        self.log_in_as(self.ali)

    def test_the_list_needs_the_same_queries_for_1_or_5_bookmarks(self):
        category = make_category(self.ali, 'Django')
        django = make_tag(self.ali, 'django')
        login = make_tag(self.ali, 'login')

        make_bookmark(self.ali, category=category).tags.add(django, login)
        with_one = self.count_queries(list_url())

        for number in range(4):
            make_bookmark(self.ali, category=category).tags.add(django, login)
        with_five = self.count_queries(list_url())

        self.assertEqual(with_one, with_five)
