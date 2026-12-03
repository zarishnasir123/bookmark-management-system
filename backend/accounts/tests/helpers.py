from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

PASSWORD = 'example-Pass-2026'
FAST_HASHER = ['django.contrib.auth.hashers.MD5PasswordHasher']


@override_settings(PASSWORD_HASHERS=FAST_HASHER)
class AuthTestCase(TestCase):
    def setUp(self):
        # Rate limit counts live in the cache, so every test starts fresh.
        cache.clear()

    def make_user(self, username='ali', password=PASSWORD):
        return get_user_model().objects.create_user(username=username, password=password)

    def auth_header(self, token):
        if token is None:
            return {}
        return {'Authorization': f'Bearer {token}'}

    def get_json(self, url_name, token=None):
        return self.client.get(reverse(url_name), headers=self.auth_header(token))

    def post_json(self, url_name, data, token=None):
        return self.client.post(
            reverse(url_name), data, content_type='application/json', headers=self.auth_header(token)
        )

    def patch_json(self, url_name, data, token=None):
        return self.client.patch(
            reverse(url_name), data, content_type='application/json', headers=self.auth_header(token)
        )

    def log_in(self, username='ali', password=PASSWORD):
        response = self.post_json('accounts:login', {'username': username, 'password': password})
        return response.json()
