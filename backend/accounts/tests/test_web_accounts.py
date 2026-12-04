from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from accounts.tokens import make_tokens, read_token
from core.testing import FAST_HASHER

User = get_user_model()
PASSWORD = 'copper.lantern_84!'
NEW_PASSWORD = 'velvet.castle_51!'


@override_settings(PASSWORD_HASHERS=FAST_HASHER)
class BrowserAccountTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_registration_and_login_create_a_session_then_logout_clears_it(self):
        self.assertContains(self.client.get(reverse('site:home')), reverse('site:register'))
        register = reverse('site:register')
        login = reverse('site:login')
        dashboard = reverse('site:dashboard')
        self.assertRedirects(self.client.get(dashboard), f'{login}?next={dashboard}')

        data = {'username': 'reader', 'password1': PASSWORD, 'password2': PASSWORD}
        self.assertContains(self.client.post(register, {**data, 'password2': 'wrong'}), 'match')
        self.assertRedirects(self.client.post(register, data), login)
        user = User.objects.get(username='reader')
        self.assertTrue(user.check_password(PASSWORD))
        self.assertFalse(user.is_staff)
        self.assertContains(self.client.post(register, data), 'already exists')

        self.assertContains(
            self.client.post(login, {'username': user.username, 'password': 'wrong'}),
            'correct username and password',
        )
        self.assertRedirects(
            self.client.post(login, {
                'username': user.username, 'password': PASSWORD, 'next': 'https://example.com/',
            }),
            dashboard,
        )
        self.assertEqual(self.client.get(dashboard).status_code, 200)
        self.assertEqual(self.client.get(reverse('site:logout')).status_code, 405)
        self.assertRedirects(self.client.post(reverse('site:logout')), reverse('site:home'))
        self.assertRedirects(self.client.get(dashboard), f'{login}?next={dashboard}')

    def test_profile_and_password_changes_keep_the_current_session(self):
        user = User.objects.create_user(username='reader', password=PASSWORD)
        access = make_tokens(user)['access']
        self.client.force_login(user)
        other_session = Client()
        other_session.force_login(user)

        profile = reverse('site:profile')
        self.assertRedirects(self.client.post(profile, {
            'username': 'reader_two', 'email': 'reader@example.com',
        }), profile)
        user.refresh_from_db()
        self.assertEqual(user.email, 'reader@example.com')

        change = reverse('site:password_change')
        data = {'new_password1': NEW_PASSWORD, 'new_password2': NEW_PASSWORD}
        self.assertContains(self.client.post(change, {**data, 'old_password': 'wrong'}), 'incorrectly')
        self.assertRedirects(self.client.post(change, {**data, 'old_password': PASSWORD}), profile)
        self.assertContains(self.client.get(profile), 'reader_two')
        self.assertEqual(other_session.get(profile).status_code, 302)
        user.refresh_from_db()
        self.assertTrue(user.check_password(NEW_PASSWORD))
        self.assertIsNone(read_token(access, 'access'))

    def test_logout_confirmation_keeps_the_session_until_a_post(self):
        self.client.force_login(User.objects.create_user(username='reader'))
        confirmation = reverse('site:logout_confirm')
        dashboard = reverse('site:dashboard')
        self.assertContains(self.client.get(dashboard), f'href="{confirmation}"')

        response = self.client.get(confirmation)
        self.assertContains(response, 'Log out of BookMark?')
        self.assertContains(response, f'action="{reverse("site:logout")}"')
        self.assertEqual(self.client.get(dashboard).status_code, 200)
        self.assertEqual(self.client.post(confirmation).status_code, 405)

        self.assertRedirects(self.client.post(reverse('site:logout')), reverse('site:home'))
        self.assertRedirects(self.client.get(dashboard), f'{reverse("site:login")}?next={dashboard}')

    def test_login_and_logout_require_csrf_tokens(self):
        user = User.objects.create_user(username='reader', password=PASSWORD)
        client = Client(enforce_csrf_checks=True)
        login = reverse('site:login')
        data = {'username': user.username, 'password': PASSWORD}

        self.assertEqual(client.get(login).status_code, 200)
        self.assertEqual(client.post(login, data).status_code, 403)
        csrf = client.cookies['csrftoken'].value
        self.assertEqual(client.post(login, data, headers={'X-CSRFToken': csrf}).status_code, 302)
        self.assertEqual(client.post(reverse('site:logout')).status_code, 403)
        self.assertEqual(client.get(reverse('site:dashboard')).status_code, 200)
