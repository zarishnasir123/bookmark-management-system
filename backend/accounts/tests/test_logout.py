from datetime import timedelta

from django.test import override_settings

from accounts.models import BlacklistedToken
from accounts.tokens import make_token, make_tokens

from .helpers import AuthTestCase


class LogoutTests(AuthTestCase):
    def setUp(self):
        super().setUp()
        self.user = self.make_user('ali')
        self.tokens = make_tokens(self.user)

    def log_out(self):
        return self.post_json(
            'accounts:logout', {'refresh': self.tokens['refresh']}, token=self.tokens['access']
        )

    def test_logout_answers_ok(self):
        response = self.log_out()

        self.assertEqual(response.status_code, 200)

    def test_after_logout_the_access_token_stops_working(self):
        self.log_out()

        response = self.get_json('accounts:me', token=self.tokens['access'])

        self.assertEqual(response.status_code, 401)

    def test_after_logout_the_refresh_token_stops_working(self):
        self.log_out()

        response = self.post_json('accounts:refresh', {'refresh': self.tokens['refresh']})

        self.assertEqual(response.status_code, 401)

    def test_logout_needs_the_refresh_token(self):
        response = self.post_json('accounts:logout', {}, token=self.tokens['access'])

        self.assertEqual(response.status_code, 400)

    def test_logout_needs_a_valid_access_token(self):
        response = self.post_json('accounts:logout', {'refresh': self.tokens['refresh']})

        self.assertEqual(response.status_code, 401)

    def test_logging_in_again_works_after_logout(self):
        self.log_out()

        self.assertIn('access', self.log_in())

    def test_someone_elses_refresh_token_is_not_cancelled(self):
        saras_tokens = make_tokens(self.make_user('sara'))

        response = self.post_json(
            'accounts:logout', {'refresh': saras_tokens['refresh']}, token=self.tokens['access']
        )
        self.assertEqual(response.status_code, 401)
        self.assertEqual(self.get_json('accounts:me', token=self.tokens['access']).status_code, 200)

        # Ali's logout must not log Sara out: Sara's refresh token still works.
        response = self.post_json('accounts:refresh', {'refresh': saras_tokens['refresh']})
        self.assertEqual(response.status_code, 200)

    def test_invalid_or_unpaired_refresh_leaves_both_tokens_active(self):
        other_pair = make_tokens(self.user)
        invalid = ['invalid', False, {}, self.tokens['access'], other_pair['refresh']]
        for token in invalid:
            with self.subTest(token_type=type(token)):
                response = self.post_json(
                    'accounts:logout', {'refresh': token}, token=self.tokens['access'],
                )
                self.assertEqual(response.status_code, 401)
                self.assertFalse(BlacklistedToken.objects.exists())
        self.assertEqual(self.log_out().status_code, 200)
        response = self.post_json('accounts:refresh', {'refresh': other_pair['refresh']})
        self.assertEqual(response.status_code, 200)

    def test_expired_refresh_is_refused_without_revoking_access(self):
        with override_settings(REFRESH_TOKEN_LIFETIME=timedelta(seconds=-1)):
            self.tokens = make_tokens(self.user)
        self.assertEqual(self.log_out().status_code, 401)
        self.assertFalse(BlacklistedToken.objects.exists())
        self.assertEqual(self.get_json('accounts:me', token=self.tokens['access']).status_code, 200)

    def test_refresh_can_recover_logout_after_access_expires(self):
        with override_settings(ACCESS_TOKEN_LIFETIME=timedelta(seconds=-1)):
            self.tokens = make_tokens(self.user)
        self.assertEqual(self.log_out().status_code, 401)
        response = self.post_json('accounts:refresh', {'refresh': self.tokens['refresh']})
        self.assertEqual(response.status_code, 200)
        self.tokens = response.json()
        self.assertEqual(self.log_out().status_code, 200)

    def test_used_refresh_does_not_partially_revoke_the_pair(self):
        response = self.post_json('accounts:refresh', {'refresh': self.tokens['refresh']})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.log_out().status_code, 401)
        self.assertEqual(BlacklistedToken.objects.count(), 1)
        self.assertEqual(self.get_json('accounts:me', token=self.tokens['access']).status_code, 200)

    def test_legacy_access_can_continue_until_refresh_issues_a_linked_pair(self):
        self.tokens['access'] = make_token(self.user, 'access', jti='legacy-access')
        self.assertEqual(self.get_json('accounts:me', token=self.tokens['access']).status_code, 200)
        self.assertEqual(self.log_out().status_code, 401)
        response = self.post_json('accounts:refresh', {'refresh': self.tokens['refresh']})
        self.assertEqual(response.status_code, 200)
        self.tokens = response.json()
        self.assertEqual(self.log_out().status_code, 200)
