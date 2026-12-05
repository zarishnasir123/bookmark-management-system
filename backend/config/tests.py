import os
import subprocess
import sys
from unittest import mock

from django.conf import settings
from django.core.management.utils import get_random_secret_key
from django.test import SimpleTestCase

from .env import env_bool, env_list


def run_in_new_process(command, **env_changes):
    """Run a command from backend/ in a fresh Python, with some environment variables changed."""
    env = dict(os.environ)
    env.update(env_changes)
    return subprocess.run(
        [sys.executable, *command],
        cwd=settings.BASE_DIR,
        env=env,
        capture_output=True,
        text=True,
    )


class EnvHelperTests(SimpleTestCase):
    def test_env_list_splits_on_commas_and_skips_empty_pieces(self):
        with mock.patch.dict(os.environ, {'BOOKMARK_TEST_LIST': ' a.com, b.com ,, '}):
            self.assertEqual(env_list('BOOKMARK_TEST_LIST'), ['a.com', 'b.com'])

    def test_env_list_uses_the_default_when_the_variable_is_missing(self):
        self.assertEqual(env_list('BOOKMARK_TEST_MISSING', 'x.com,y.com'), ['x.com', 'y.com'])

    def test_env_bool_is_true_only_for_exactly_true(self):
        for value in ['true', '1', 'yes', 'False', '']:
            with self.subTest(value=value):
                with mock.patch.dict(os.environ, {'BOOKMARK_TEST_BOOL': value}):
                    self.assertFalse(env_bool('BOOKMARK_TEST_BOOL'))

        with mock.patch.dict(os.environ, {'BOOKMARK_TEST_BOOL': 'True'}):
            self.assertTrue(env_bool('BOOKMARK_TEST_BOOL'))
        self.assertFalse(env_bool('BOOKMARK_TEST_MISSING'))


class StartUpTests(SimpleTestCase):
    """These start the project in a new process, so they take a second each."""

    def test_the_project_will_not_start_without_a_secret_key(self):
        result = run_in_new_process(['-c', 'import config.settings'], DJANGO_SECRET_KEY='')

        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Set DJANGO_SECRET_KEY', result.stderr)

    def test_the_online_settings_pass_djangos_deploy_checklist(self):
        result = run_in_new_process(
            ['manage.py', 'check', '--deploy', '--fail-level', 'WARNING'],
            DJANGO_SECRET_KEY=get_random_secret_key(),
            DJANGO_DEBUG='False',
            DJANGO_HTTPS='True',
            DJANGO_ALLOWED_HOSTS='bookmarks.example.com',
            DJANGO_RATE_LIMIT_REDIS_URL='rediss://redis.example.com:6379/0',
        )

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_deploy_check_flags_process_local_rate_limits(self):
        result = run_in_new_process(
            ['manage.py', 'check', '--deploy', '--fail-level', 'WARNING'],
            DJANGO_SECRET_KEY=get_random_secret_key(),
            DJANGO_DEBUG='False',
            DJANGO_HTTPS='True',
            DJANGO_RATE_LIMIT_REDIS_URL='',
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('core.W001', result.stderr)

    def test_forwarded_https_requires_explicit_proxy_trust(self):
        script = (
            'import django; django.setup(); from django.test import Client; '
            'response = Client().get("/api/health/", headers={"X-Forwarded-Proto": "https"}); '
            'print(response.status_code)'
        )
        for trust_proxy, status in [('False', '301'), ('True', '200')]:
            with self.subTest(trust_proxy=trust_proxy):
                result = run_in_new_process(
                    ['-c', script],
                    DJANGO_SETTINGS_MODULE='config.settings',
                    DJANGO_SECRET_KEY=get_random_secret_key(),
                    DJANGO_DEBUG='False',
                    DJANGO_HTTPS='True',
                    DJANGO_TRUST_PROXY_HTTPS=trust_proxy,
                    DJANGO_SERVE_STATIC='False',
                    DJANGO_ALLOWED_HOSTS='testserver',
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.strip(), status)

    def test_invalid_proxy_network_is_rejected_at_startup(self):
        result = run_in_new_process(
            ['-c', 'import config.settings'], DJANGO_TRUSTED_PROXY_NETWORKS='invalid-network',
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('DJANGO_TRUSTED_PROXY_NETWORKS', result.stderr)
