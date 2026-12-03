from django.contrib.auth import get_user_model
from django.urls import reverse

from .helpers import PASSWORD, AuthTestCase


class RegisterTests(AuthTestCase):
    def register(self, **changes):
        data = {
            'username': 'ali',
            'email': 'ali@example.com',
            'password1': PASSWORD,
            'password2': PASSWORD,
        }
        data.update(changes)
        return self.post_json('accounts:register', data)

    def test_register_creates_an_account_that_can_log_in(self):
        response = self.register()

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()['username'], 'ali')
        self.assertNotIn('password', response.json())
        self.assertIn('access', self.log_in())

    def test_email_is_optional(self):
        response = self.register(email='')

        self.assertEqual(response.status_code, 201)

    def test_a_taken_username_in_any_case_is_refused(self):
        self.make_user('ali')

        response = self.register(username='ALI')

        self.assertEqual(response.status_code, 400)
        self.assertIn('username', response.json()['details'])

    def test_passwords_that_do_not_match_are_refused(self):
        response = self.register(password2='something-Else-2026')

        self.assertEqual(response.status_code, 400)
        self.assertIn('password2', response.json()['details'])

    def test_a_weak_password_is_refused(self):
        response = self.register(password1='12345678', password2='12345678')

        self.assertEqual(response.status_code, 400)
        self.assertIn('password2', response.json()['details'])

    def test_broken_json_is_refused(self):
        response = self.client.post(
            reverse('accounts:register'), '{"username": ', content_type='application/json'
        )

        self.assertEqual(response.status_code, 400)

    def test_the_password_is_stored_hashed_not_as_plain_text(self):
        self.register()

        user = get_user_model().objects.get(username='ali')
        self.assertNotEqual(user.password, PASSWORD)
        self.assertTrue(user.check_password(PASSWORD))

    def test_too_many_tries_are_blocked(self):
        for number in range(10):
            self.register(username=f'user{number}')

        response = self.register(username='one-more')

        self.assertEqual(response.status_code, 429)
