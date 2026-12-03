from django.core.cache import cache
from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext

from accounts.tokens import make_tokens

FAST_HASHER = ['django.contrib.auth.hashers.MD5PasswordHasher']


@override_settings(PASSWORD_HASHERS=FAST_HASHER)
class ApiTestCase(TestCase):
    """Send JSON requests to the API, with or without a login token."""

    def setUp(self):
        cache.clear()
        self.token = None

    def log_in_as(self, user):
        self.token = make_tokens(user)['access']

    def auth_header(self):
        if self.token is None:
            return {}
        return {'Authorization': f'Bearer {self.token}'}

    def get(self, url):
        return self.client.get(url, headers=self.auth_header())

    def post(self, url, data):
        return self.client.post(
            url, data, content_type='application/json', headers=self.auth_header()
        )

    def put(self, url, data):
        return self.client.put(
            url, data, content_type='application/json', headers=self.auth_header()
        )

    def patch(self, url, data):
        return self.client.patch(
            url, data, content_type='application/json', headers=self.auth_header()
        )

    def delete(self, url):
        return self.client.delete(url, headers=self.auth_header())

    def count_queries(self, url):
        """How many database queries one GET request needs."""
        with CaptureQueriesContext(connection) as queries:
            response = self.get(url)
        self.assertEqual(response.status_code, 200)
        return len(queries)
