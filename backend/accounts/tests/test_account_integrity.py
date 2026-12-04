from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.utils import timezone

from accounts.forms import DUPLICATE_USERNAME, MeForm, RegisterForm, save_account
from accounts.models import BlacklistedToken

from .helpers import PASSWORD, AuthTestCase

User = get_user_model()


class AccountIntegrityTests(AuthTestCase):
    def test_the_database_enforces_username_uniqueness_across_case(self):
        self.make_user('Reader')
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.make_user('reader')

    def test_two_prevalidated_registrations_cannot_both_claim_a_name(self):
        first = RegisterForm({'username': 'Reader', 'password1': PASSWORD, 'password2': PASSWORD})
        second = RegisterForm({'username': 'reader', 'password1': PASSWORD, 'password2': PASSWORD})
        self.assertTrue(first.is_valid())
        self.assertTrue(second.is_valid())
        self.assertIsNotNone(save_account(first))
        self.assertIsNone(save_account(second))
        self.assertEqual(second.errors['username'], [DUPLICATE_USERNAME])
        self.assertEqual(User.objects.filter(username__iexact='reader').count(), 1)

    def test_a_prevalidated_profile_rename_can_lose_to_a_registration(self):
        user = self.make_user('reader')
        form = MeForm({'username': 'NewName', 'email': 'reader@example.com'}, instance=user)
        self.assertTrue(form.is_valid())
        self.make_user('newname')
        self.assertIsNone(save_account(form))
        self.assertEqual(form.errors['username'], [DUPLICATE_USERNAME])
        user.refresh_from_db()
        self.assertEqual(user.username, 'reader')
        self.assertEqual(user.email, '')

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
