from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone

from accounts.emails import DUPLICATE_EMAIL
from accounts.forms import DUPLICATE_USERNAME, MeForm, RegisterForm, save_account
from accounts.models import BlacklistedToken
from accounts.tokens import make_tokens, read_token

from .helpers import PASSWORD, AuthTestCase

User = get_user_model()


class AccountIntegrityTests(AuthTestCase):
    def test_the_database_enforces_username_uniqueness_across_case(self):
        self.make_user('Reader')
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.make_user('reader')

    def test_the_database_rejects_unicode_casefold_equivalents(self):
        for username, variant in [('ÄReader', 'äreader'), ('Straße', 'STRASSE'), ('Café', 'Cafe\u0301')]:
            with self.subTest(username=username):
                self.make_user(username)
                with self.assertRaises(IntegrityError), transaction.atomic():
                    User.objects.bulk_create([User(username=variant)])

    def test_registration_profile_and_login_share_unicode_matching(self):
        registered = self.make_user('ÄReader')
        claim = {'username': 'äreader', 'password1': PASSWORD, 'password2': PASSWORD}
        duplicate = self.post_json('accounts:register', claim)
        self.assertEqual(duplicate.status_code, 400)
        self.assertEqual(duplicate.json()['details']['username'], [DUPLICATE_USERNAME])

        login = self.post_json('accounts:login', {'username': 'äREADER', 'password': PASSWORD})
        self.assertEqual(login.status_code, 200)
        self.assertEqual(read_token(login.json()['access'], 'access'), registered)

        other = self.make_user('someone_else')
        self.assertIsNone(save_account(MeForm({'username': 'äreader'}, instance=other)))
        other.refresh_from_db()
        self.assertEqual(other.username, 'someone_else')

    def test_two_prevalidated_registrations_cannot_both_claim_a_name(self):
        first = RegisterForm({'username': 'ÄReader', 'password1': PASSWORD, 'password2': PASSWORD})
        second = RegisterForm({'username': 'äreader', 'password1': PASSWORD, 'password2': PASSWORD})
        self.assertTrue(first.is_valid())
        self.assertTrue(second.is_valid())
        self.assertIsNotNone(save_account(first))
        self.assertIsNone(save_account(second))
        self.assertEqual(second.errors['username'], [DUPLICATE_USERNAME])
        self.assertEqual(User.objects.matching_username('äreader').count(), 1)

    def test_a_prevalidated_profile_rename_can_lose_to_a_registration(self):
        user = self.make_user('reader')
        form = MeForm({'username': 'ÄName', 'email': 'reader@example.com'}, instance=user)
        self.assertTrue(form.is_valid())
        self.make_user('äname')
        self.assertIsNone(save_account(form))
        self.assertEqual(form.errors['username'], [DUPLICATE_USERNAME])
        user.refresh_from_db()
        self.assertEqual(user.username, 'reader')
        self.assertEqual(user.email, '')

    def test_email_is_optional_and_supplied_emails_are_unique_on_signup(self):
        passwords = {'password1': PASSWORD, 'password2': PASSWORD}
        created = self.post_json('accounts:register', {
            **passwords, 'username': 'reader', 'email': 'reader@example.com',
        })
        self.assertEqual(created.status_code, 201)

        duplicate = {**passwords, 'username': 'other', 'email': ' READER@Example.com '}
        api_response = self.post_json('accounts:register', duplicate)
        self.assertEqual(api_response.status_code, 400)
        self.assertEqual(api_response.json()['details']['email'], [DUPLICATE_EMAIL])
        browser_response = self.client.post(reverse('site:register'), duplicate)
        self.assertEqual(browser_response.context['form'].errors['email'], [DUPLICATE_EMAIL])
        self.assertFalse(User.objects.filter(username='other').exists())

        for username in ('no_email_one', 'no_email_two'):
            response = self.post_json('accounts:register', {**passwords, 'username': username})
            self.assertEqual(response.status_code, 201)
        self.assertEqual(User.objects.filter(email='').count(), 2)

    def test_profile_can_reuse_its_email_and_rejects_another_accounts_email(self):
        user = User.objects.create_user('reader', email='reader@example.com', password=PASSWORD)
        other = User.objects.create_user('other', email='other@example.com', password=PASSWORD)
        access = make_tokens(user)['access']
        updated = self.patch_json('accounts:me', {'email': 'Reader@example.com'}, token=access)
        self.assertEqual(updated.status_code, 200)

        duplicate = self.patch_json('accounts:me', {'email': other.email}, token=access)
        self.assertEqual(duplicate.status_code, 400)
        self.assertEqual(duplicate.json()['details']['email'], [DUPLICATE_EMAIL])
        user.refresh_from_db()
        self.assertEqual(user.email, 'Reader@example.com')

    def test_database_rejects_duplicate_email_on_a_direct_insert(self):
        User.objects.create_user('reader', email='reader@example.com')
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.bulk_create([User(username='other', email=' READER@Example.com ')])

    def test_two_prevalidated_signups_cannot_both_claim_the_same_email(self):
        passwords = {'password1': PASSWORD, 'password2': PASSWORD}
        first = RegisterForm({**passwords, 'username': 'reader', 'email': 'shared@example.com'})
        second = RegisterForm({**passwords, 'username': 'other', 'email': 'Shared@example.com'})
        self.assertTrue(first.is_valid())
        self.assertTrue(second.is_valid())
        self.assertIsNotNone(save_account(first))
        self.assertIsNone(save_account(second))
        self.assertEqual(second.errors['email'], [DUPLICATE_EMAIL])
        self.assertEqual(User.objects.matching_email('shared@example.com').count(), 1)

    def test_cleanup_removes_only_expired_revocations_and_can_be_repeated(self):
        user = self.make_user()
        now = timezone.now()
        for jti, expiry in {
            'old': now - timedelta(seconds=1),
            'boundary': now,
            'live': now + timedelta(minutes=1),
        }.items():
            BlacklistedToken.objects.create(user=user, jti=jti, expires_at=expiry)

        stdout = StringIO()
        with patch('accounts.management.commands.prune_expired_tokens.timezone.now', return_value=now):
            call_command('prune_expired_tokens', stdout=stdout)
            call_command('prune_expired_tokens', stdout=stdout)
        self.assertEqual(list(BlacklistedToken.objects.values_list('jti', flat=True)), ['live'])
        self.assertIn('Removed 2', stdout.getvalue())
        self.assertIn('Removed 0', stdout.getvalue())
