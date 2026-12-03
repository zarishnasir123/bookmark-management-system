from accounts.tokens import make_tokens

from .helpers import PASSWORD, AuthTestCase

NEW_PASSWORD = 'brand-New-pass-2026'


class PasswordChangeTests(AuthTestCase):
    def setUp(self):
        super().setUp()
        self.tokens = make_tokens(self.make_user('ali'))

    def change_password(self, old=PASSWORD, new=NEW_PASSWORD):
        data = {'old_password': old, 'new_password1': new, 'new_password2': new}
        return self.post_json('accounts:password_change', data, token=self.tokens['access'])

    def test_a_wrong_old_password_is_refused(self):
        response = self.change_password(old='not-my-password')

        self.assertEqual(response.status_code, 400)
        self.assertIn('old_password', response.json()['details'])

    def test_a_weak_new_password_is_refused(self):
        response = self.change_password(new='12345678')

        self.assertEqual(response.status_code, 400)

    def test_after_a_change_only_the_new_password_works(self):
        self.change_password()

        old_login = self.post_json('accounts:login', {'username': 'ali', 'password': PASSWORD})
        self.assertEqual(old_login.status_code, 401)
        self.assertIn('access', self.log_in(password=NEW_PASSWORD))

    def test_after_a_change_all_old_tokens_stop_working(self):
        self.change_password()

        self.assertEqual(self.get_json('accounts:me', token=self.tokens['access']).status_code, 401)
        refresh = self.post_json('accounts:refresh', {'refresh': self.tokens['refresh']})
        self.assertEqual(refresh.status_code, 401)

    def test_the_change_gives_this_device_new_tokens(self):
        new_tokens = self.change_password().json()

        response = self.get_json('accounts:me', token=new_tokens['access'])

        self.assertEqual(response.status_code, 200)
