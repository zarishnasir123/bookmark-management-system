from datetime import timedelta

import jwt
from django.conf import settings
from django.test import override_settings

from accounts.tokens import blacklist, make_tokens

from .helpers import AuthTestCase


class TokenCheckTests(AuthTestCase):
    def setUp(self):
        super().setUp()
        self.ali = self.make_user('ali')

    def payload_of(self, token):
        return jwt.decode(token, settings.SECRET_KEY, algorithms=['HS256'])

    def test_a_valid_access_token_gets_in(self):
        token = make_tokens(self.ali)['access']

        response = self.get_json('accounts:me', token=token)

        self.assertEqual(response.status_code, 200)

    def test_no_token_gets_401(self):
        response = self.get_json('accounts:me')

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response['WWW-Authenticate'], 'Bearer')

    def test_a_broken_token_gets_401(self):
        response = self.get_json('accounts:me', token='not-a-real-token')

        self.assertEqual(response.status_code, 401)

    def test_a_refresh_token_cannot_be_used_as_an_access_token(self):
        token = make_tokens(self.ali)['refresh']

        response = self.get_json('accounts:me', token=token)

        self.assertEqual(response.status_code, 401)

    @override_settings(ACCESS_TOKEN_LIFETIME=timedelta(seconds=-1))
    def test_an_expired_token_gets_401(self):
        token = make_tokens(self.ali)['access']

        response = self.get_json('accounts:me', token=token)

        self.assertEqual(response.status_code, 401)

    def test_a_token_signed_with_another_key_gets_401(self):
        payload = self.payload_of(make_tokens(self.ali)['access'])
        forged = jwt.encode(payload, 'a-different-secret-key-made-by-an-attacker', algorithm='HS256')

        response = self.get_json('accounts:me', token=forged)

        self.assertEqual(response.status_code, 401)

    def test_an_unsigned_token_gets_401(self):
        payload = self.payload_of(make_tokens(self.ali)['access'])
        unsigned = jwt.encode(payload, None, algorithm='none')

        response = self.get_json('accounts:me', token=unsigned)

        self.assertEqual(response.status_code, 401)

    def test_an_admin_session_does_not_count_on_the_api(self):
        self.client.force_login(self.ali)

        response = self.get_json('accounts:me')

        self.assertEqual(response.status_code, 401)

    def test_the_admin_is_not_checked_for_tokens(self):
        # The token check is only for /api/ addresses. The admin has its own login page.
        response = self.client.get('/admin/')

        self.assertEqual(response.status_code, 302)
        self.assertIn('/admin/login/', response['Location'])

    def test_blacklisting_a_broken_token_does_nothing(self):
        self.assertFalse(blacklist('not-a-real-token'))


class RefreshTests(AuthTestCase):
    def setUp(self):
        super().setUp()
        self.tokens = make_tokens(self.make_user('ali'))

    def test_refresh_gives_a_new_pair(self):
        response = self.post_json('accounts:refresh', {'refresh': self.tokens['refresh']})

        self.assertEqual(response.status_code, 200)
        self.assertNotEqual(response.json()['refresh'], self.tokens['refresh'])
        self.assertIn('access', response.json())

    def test_a_refresh_token_works_only_once(self):
        self.post_json('accounts:refresh', {'refresh': self.tokens['refresh']})

        response = self.post_json('accounts:refresh', {'refresh': self.tokens['refresh']})

        self.assertEqual(response.status_code, 401)

    def test_an_access_token_cannot_refresh(self):
        response = self.post_json('accounts:refresh', {'refresh': self.tokens['access']})

        self.assertEqual(response.status_code, 401)
