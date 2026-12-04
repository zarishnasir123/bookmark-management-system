import os
from ipaddress import ip_network
from unittest import skipUnless
from unittest.mock import Mock, patch
from uuid import uuid4

from django.test import RequestFactory, SimpleTestCase, override_settings
from django.urls import reverse
from redis.exceptions import ConnectionError as RedisConnectionError

from .ratelimit import INCREMENT_WITH_EXPIRY, client_ip, redis_client, too_many_tries


@override_settings(RATE_LIMIT_TRUSTED_PROXIES=(ip_network('10.10.0.0/24'),))
class ClientAddressTests(SimpleTestCase):
    def address(self, peer, forwarded):
        request = RequestFactory().get('/', REMOTE_ADDR=peer, HTTP_X_FORWARDED_FOR=forwarded)
        return client_ip(request)

    def test_forwarding_header_from_untrusted_peer_is_ignored(self):
        self.assertEqual(self.address('203.0.113.8', '192.0.2.52'), '203.0.113.8')

    def test_only_trusted_hops_to_the_right_of_the_client_are_skipped(self):
        forwarded = '192.0.2.52, 203.0.113.8, 10.10.0.2'
        self.assertEqual(self.address('10.10.0.3', forwarded), '203.0.113.8')

    def test_malformed_forwarding_falls_back_to_the_peer(self):
        self.assertEqual(self.address('10.10.0.3', '192.0.2.52, invalid'), '10.10.0.3')

    def test_ipv4_mapped_address_uses_the_same_bucket(self):
        self.assertEqual(self.address('::ffff:203.0.113.8', ''), '203.0.113.8')


@override_settings(RATE_LIMIT_REDIS_URL='redis://localhost:6379/0', RATE_LIMIT_KEY_PREFIX='test')
class RedisRateLimitTests(SimpleTestCase):
    def test_workers_send_the_same_key_and_use_one_atomic_operation(self):
        first = Mock()
        second = Mock()
        first.eval.return_value = 1
        second.eval.return_value = 2
        request = RequestFactory().get('/', REMOTE_ADDR='192.0.2.40')
        with patch('core.ratelimit.redis_client', side_effect=[first, second]):
            self.assertFalse(too_many_tries(request, 'login', limit=1))
            self.assertTrue(too_many_tries(request, 'login', limit=1))

        for worker in (first, second):
            worker.eval.assert_called_once_with(INCREMENT_WITH_EXPIRY, 1, 'test:login:192.0.2.40', 60)

    @patch('core.ratelimit.redis_client')
    def test_store_failure_returns_503_for_browser_and_api(self, client):
        client.return_value.eval.side_effect = RedisConnectionError
        login = self.client.post(reverse('accounts:login'), {}, content_type='application/json')
        public = self.client.get(reverse('site:explore'))
        for response in [login, public]:
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.headers['Retry-After'], '5')
            self.assertIn('no-store', response.headers['Cache-Control'])


TEST_REDIS_URL = os.environ.get('DJANGO_TEST_RATE_LIMIT_REDIS_URL', '')


@skipUnless(TEST_REDIS_URL, 'Set DJANGO_TEST_RATE_LIMIT_REDIS_URL to a test Redis server.')
class RedisRateLimitIntegrationTests(SimpleTestCase):
    def test_a_second_connection_shares_counter_and_counter_has_expiry(self):
        prefix = f'bookmarks:test:{uuid4().hex}'
        address = '192.0.2.40'
        key = f'{prefix}:login:{address}'
        with override_settings(RATE_LIMIT_REDIS_URL=TEST_REDIS_URL, RATE_LIMIT_KEY_PREFIX=prefix):
            first = redis_client(TEST_REDIS_URL)
            redis_client.cache_clear()
            second = redis_client(TEST_REDIS_URL)
            request = RequestFactory().get('/', REMOTE_ADDR=address)
            try:
                with patch('core.ratelimit.redis_client', side_effect=[first, second]):
                    self.assertFalse(too_many_tries(request, 'login', limit=1))
                    self.assertTrue(too_many_tries(request, 'login', limit=1))
                self.assertGreater(first.ttl(key), 0)
                self.assertEqual(first.get(key), b'2')
            finally:
                first.close()
                second.close()
                redis_client.cache_clear()
