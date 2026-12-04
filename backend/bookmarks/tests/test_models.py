from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from bookmarks.models import CATEGORY_COLORS, Bookmark, Category, Tag

from .helpers import make_bookmark, make_category, make_tag, make_user

FOREIGN_TAG_ERROR = 'Choose tags belonging to the bookmark owner.'


class RelationshipOwnershipTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = make_user('reader')
        cls.other = make_user('other')
        cls.category = make_category(cls.owner, 'Personal')
        cls.foreign_category = make_category(cls.other, 'Foreign')
        cls.tag = make_tag(cls.owner, 'Personal')
        cls.foreign_tag = make_tag(cls.other, 'Foreign')
        cls.bookmark = make_bookmark(cls.owner, category=cls.category)

    def test_direct_saves_reject_a_category_belonging_to_someone_else(self):
        with self.assertRaisesMessage(ValidationError, 'Choose one of your own categories.'):
            make_bookmark(self.owner, category=self.foreign_category)
        self.bookmark.category = self.foreign_category
        with self.assertRaisesMessage(ValidationError, 'Choose one of your own categories.'):
            self.bookmark.save(update_fields=['category_id'])
        self.bookmark.refresh_from_db()
        self.assertEqual(self.bookmark.category, self.category)

    def test_relationship_manager_rejects_foreign_tags_in_both_directions(self):
        self.bookmark.tags.add(self.tag)
        with self.assertRaisesMessage(ValidationError, FOREIGN_TAG_ERROR), transaction.atomic():
            self.bookmark.tags.set([self.foreign_tag])
        with self.assertRaisesMessage(ValidationError, FOREIGN_TAG_ERROR), transaction.atomic():
            self.foreign_tag.bookmarks.add(self.bookmark)
        self.assertEqual(list(self.bookmark.tags.all()), [self.tag])

    def test_unsaved_owner_changes_cannot_make_a_foreign_link_valid(self):
        self.bookmark.owner = self.other
        with self.assertRaisesMessage(ValidationError, FOREIGN_TAG_ERROR), transaction.atomic():
            self.bookmark.tags.add(self.foreign_tag)
        self.bookmark.category = self.foreign_category
        with self.assertRaisesMessage(ValidationError, 'The owner of an existing record cannot change.'):
            self.bookmark.save(update_fields=['category'])

    def test_owners_cannot_be_reassigned_through_model_save(self):
        for record in [self.bookmark, self.category, self.tag]:
            with self.subTest(model=type(record).__name__):
                record.owner = self.other
                with self.assertRaisesMessage(ValidationError, 'The owner of an existing record cannot change.'):
                    record.save()
                record.refresh_from_db()
                self.assertEqual(record.owner, self.owner)


class LabelTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.ali = make_user('ali')
        cls.sara = make_user('sara')

    def test_same_category_name_twice_for_one_user_fails(self):
        make_category(self.ali, 'Django')
        with self.assertRaises(IntegrityError):
            # atomic() keeps the test working after the database error.
            with transaction.atomic():
                make_category(self.ali, 'Django')

    def test_category_name_rule_ignores_case(self):
        make_category(self.ali, 'Django')
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                make_category(self.ali, 'django')

    def test_tag_name_rule_ignores_case(self):
        make_tag(self.ali, 'login')
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                make_tag(self.ali, 'LOGIN')

    def test_two_users_can_share_a_name(self):
        make_category(self.ali, 'Django')
        make_category(self.sara, 'Django')
        self.assertEqual(Category.objects.filter(name='Django').count(), 2)

    def test_model_check_explains_a_duplicate_name(self):
        make_category(self.ali, 'Django')
        with self.assertRaises(ValidationError) as caught:
            Category(owner=self.ali, name='DJANGO').full_clean()
        self.assertIn('You already have one with this name.', caught.exception.messages)

    def test_category_color_comes_from_the_palette(self):
        self.assertIn(make_category(self.ali, 'Django').color, CATEGORY_COLORS)


class DeleteRulesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.ali = make_user('ali')

    def test_deleting_a_category_keeps_its_bookmarks(self):
        category = make_category(self.ali, 'Django')
        bookmark = make_bookmark(self.ali, category=category)

        category.delete()

        bookmark.refresh_from_db()
        self.assertIsNone(bookmark.category)

    def test_deleting_a_tag_keeps_its_bookmarks(self):
        tag = make_tag(self.ali, 'login')
        bookmark = make_bookmark(self.ali)
        bookmark.tags.add(tag)

        tag.delete()

        self.assertTrue(Bookmark.objects.filter(pk=bookmark.pk).exists())
        self.assertFalse(bookmark.tags.exists())

    def test_deleting_a_bookmark_keeps_its_category_and_tags(self):
        category = make_category(self.ali, 'Django')
        tag = make_tag(self.ali, 'login')
        bookmark = make_bookmark(self.ali, category=category)
        bookmark.tags.add(tag)

        bookmark.delete()

        self.assertTrue(Category.objects.filter(pk=category.pk).exists())
        self.assertTrue(Tag.objects.filter(pk=tag.pk).exists())

    def test_deleting_a_user_deletes_their_data(self):
        sara = make_user('sara')
        make_category(sara, 'Django')
        make_tag(sara, 'login')
        make_bookmark(sara)
        sara_id = sara.pk

        sara.delete()

        self.assertFalse(Bookmark.objects.filter(owner_id=sara_id).exists())
        self.assertFalse(Category.objects.filter(owner_id=sara_id).exists())
        self.assertFalse(Tag.objects.filter(owner_id=sara_id).exists())


class BookmarkRulesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.ali = make_user('ali')
        cls.sara = make_user('sara')

    def test_two_users_can_save_the_same_url(self):
        url = 'https://docs.djangoproject.com/'
        make_bookmark(self.ali, url=url)
        make_bookmark(self.sara, url=url)
        self.assertEqual(Bookmark.objects.filter(url=url).count(), 2)

    def test_database_refuses_an_empty_title(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Bookmark.objects.create(owner=self.ali, title='', url='https://example.com/')

    def test_database_refuses_a_javascript_url(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Bookmark.objects.create(owner=self.ali, title='Trap', url='javascript:alert(1)')

    def test_model_check_refuses_an_ftp_url(self):
        bookmark = Bookmark(owner=self.ali, title='Files', url='ftp://example.com/notes.txt')
        with self.assertRaises(ValidationError) as caught:
            bookmark.full_clean()
        self.assertIn('url', caught.exception.message_dict)

    def test_model_check_refuses_another_users_category(self):
        saras_category = make_category(self.sara, 'Django')
        bookmark = Bookmark(
            owner=self.ali, title='Mixed up', url='https://example.com/', category=saras_category
        )
        with self.assertRaises(ValidationError) as caught:
            bookmark.full_clean()
        self.assertIn('category', caught.exception.message_dict)

    def test_model_check_accepts_a_valid_bookmark(self):
        bookmark = Bookmark(
            owner=self.ali,
            title='Fine',
            url='https://example.com/',
            category=make_category(self.ali, 'Django'),
        )
        bookmark.full_clean()

    def test_new_bookmarks_are_private(self):
        self.assertFalse(make_bookmark(self.ali).is_public)

    def test_newest_bookmarks_come_first(self):
        first = make_bookmark(self.ali, title='First')
        second = make_bookmark(self.ali, title='Second')
        self.assertEqual(list(Bookmark.objects.all()), [second, first])

    def test_domain_comes_from_the_url(self):
        bookmark = make_bookmark(self.ali, url='https://docs.djangoproject.com/en/6.1/')
        self.assertEqual(bookmark.domain, 'docs.djangoproject.com')


class SharedAtTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.ali = make_user('ali')

    def test_shared_at_fills_when_a_bookmark_becomes_public(self):
        bookmark = make_bookmark(self.ali)
        self.assertIsNone(bookmark.shared_at)

        bookmark.is_public = True
        bookmark.save()

        bookmark.refresh_from_db()
        self.assertIsNotNone(bookmark.shared_at)

    def test_shared_at_empties_when_a_bookmark_goes_private(self):
        bookmark = make_bookmark(self.ali, is_public=True)

        bookmark.is_public = False
        bookmark.save()

        bookmark.refresh_from_db()
        self.assertIsNone(bookmark.shared_at)

    def test_shared_at_stays_while_a_bookmark_stays_public(self):
        bookmark = make_bookmark(self.ali, is_public=True)
        first_shared_at = bookmark.shared_at

        bookmark.title = 'A new title'
        bookmark.save()

        bookmark.refresh_from_db()
        self.assertEqual(bookmark.shared_at, first_shared_at)

    def test_saving_only_is_public_also_saves_shared_at(self):
        bookmark = make_bookmark(self.ali)

        bookmark.is_public = True
        bookmark.save(update_fields=['is_public'])

        bookmark.refresh_from_db()
        self.assertIsNotNone(bookmark.shared_at)


class QuerySetTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.ali = make_user('ali')
        cls.sara = make_user('sara')
        cls.alis_private = make_bookmark(cls.ali, title='Ali private')
        cls.alis_public = make_bookmark(cls.ali, title='Ali public', is_public=True)
        cls.saras = make_bookmark(cls.sara, title='Sara private')

    def test_owned_by_returns_only_that_users_bookmarks(self):
        self.assertCountEqual(
            Bookmark.objects.owned_by(self.ali), [self.alis_private, self.alis_public]
        )

    def test_owned_by_returns_nothing_for_a_guest(self):
        self.assertFalse(Bookmark.objects.owned_by(AnonymousUser()).exists())

    def test_public_returns_only_public_bookmarks(self):
        self.assertEqual(list(Bookmark.objects.public()), [self.alis_public])

    def test_labels_use_owned_by_too(self):
        alis_category = make_category(self.ali, 'Django')
        make_category(self.sara, 'Django')
        self.assertEqual(list(Category.objects.owned_by(self.ali)), [alis_category])
