from django.urls import reverse

from core.testing import ApiTestCase

from .helpers import make_bookmark, make_category, make_tag, make_user


def dashboard_url():
    return reverse('bookmarks:dashboard')


class DashboardTotalsTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.ali = make_user('ali')
        self.log_in_as(self.ali)

    def test_a_new_user_sees_zeros_and_empty_lists(self):
        data = self.get(dashboard_url()).json()

        for name, number in data['totals'].items():
            with self.subTest(total=name):
                self.assertEqual(number, 0)
        self.assertEqual(data['recent'], [])
        self.assertEqual(data['top_categories'], [])

    def test_the_totals_are_counted_from_my_own_things(self):
        django = make_category(self.ali, 'Django')
        make_category(self.ali, 'Empty')
        login = make_tag(self.ali, 'login')
        make_tag(self.ali, 'unused')
        make_bookmark(self.ali, category=django).tags.add(login)
        make_bookmark(self.ali, is_public=True)
        make_bookmark(self.ali)

        # Sara's things must not change any of Ali's numbers.
        sara = make_user('sara')
        saras_category = make_category(sara, 'Django')
        make_bookmark(sara, category=saras_category, is_public=True).tags.add(make_tag(sara, 'x'))

        totals = self.get(dashboard_url()).json()['totals']

        self.assertEqual(totals, {
            'bookmarks': 3,
            'private': 2,
            'public': 1,
            'categories': 2,
            'tags': 2,
            'bookmarks_with_tags': 1,
            'categories_with_tags': 1,
        })

    def test_a_bookmark_with_many_tags_counts_once(self):
        bookmark = make_bookmark(self.ali)
        bookmark.tags.add(make_tag(self.ali, 'a'), make_tag(self.ali, 'b'), make_tag(self.ali, 'c'))

        totals = self.get(dashboard_url()).json()['totals']

        self.assertEqual(totals['bookmarks'], 1)
        self.assertEqual(totals['bookmarks_with_tags'], 1)

    def test_only_get_is_allowed(self):
        self.assertEqual(self.post(dashboard_url(), {}).status_code, 405)


class DashboardListsTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.ali = make_user('ali')
        self.log_in_as(self.ali)

    def titles(self, items):
        found = []
        for item in items:
            found.append(item['title'])
        return found

    def test_recent_shows_the_six_newest_bookmarks(self):
        make_bookmark(self.ali, title='Old favorite', is_favorite=True)
        for number in range(1, 8):
            make_bookmark(self.ali, title=f'Bookmark {number}')

        recent = self.get(dashboard_url()).json()['recent']

        # Only the newest, even before favorites: "Recently saved".
        expected = ['Bookmark 7', 'Bookmark 6', 'Bookmark 5', 'Bookmark 4', 'Bookmark 3', 'Bookmark 2']
        self.assertEqual(self.titles(recent), expected)

    def test_recent_bookmarks_have_their_category_and_tags(self):
        bookmark = make_bookmark(self.ali, category=make_category(self.ali, 'Django'))
        bookmark.tags.add(make_tag(self.ali, 'login'))

        item = self.get(dashboard_url()).json()['recent'][0]

        self.assertEqual(item['category']['name'], 'Django')
        self.assertEqual(item['tags'], ['login'])

    def test_top_categories_are_the_most_used_six(self):
        for number in range(7):
            category = make_category(self.ali, f'Category {number}')
            # The _ means "we don't need this number": the loop just runs `number` times.
            for _ in range(number):
                make_bookmark(self.ali, category=category)

        top = self.get(dashboard_url()).json()['top_categories']

        names = []
        for category in top:
            names.append(category['name'])
        expected = ['Category 6', 'Category 5', 'Category 4', 'Category 3', 'Category 2', 'Category 1']
        self.assertEqual(names, expected)
        self.assertEqual(top[0]['bookmark_count'], 6)
        self.assertIn('color', top[0])

    def test_the_dashboard_needs_the_same_queries_for_1_or_10_bookmarks(self):
        category = make_category(self.ali, 'Django')
        tag = make_tag(self.ali, 'login')

        make_bookmark(self.ali, category=category).tags.add(tag)
        with_one = self.count_queries(dashboard_url())

        for number in range(9):
            make_bookmark(self.ali, category=category).tags.add(tag)
        with_ten = self.count_queries(dashboard_url())

        self.assertEqual(with_one, with_ten)
