from .helpers import PASSWORD, AuthTestCase


class LoginTests(AuthTestCase):
    def setUp(self):
        super().setUp()
        self.make_user('ali')

    def test_login_gives_an_access_and_a_refresh_token(self):
        tokens = self.log_in()

        self.assertIn('access', tokens)
        self.assertIn('refresh', tokens)

    def test_a_wrong_password_gets_a_general_message(self):
        response = self.post_json('accounts:login', {'username': 'ali', 'password': 'wrong-pass'})

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json(), {'error': 'Wrong username or password.'})

    def test_an_unknown_user_gets_the_same_message(self):
        response = self.post_json('accounts:login', {'username': 'nobody', 'password': PASSWORD})

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json(), {'error': 'Wrong username or password.'})

    def test_a_missing_field_is_refused(self):
        response = self.post_json('accounts:login', {'username': 'ali'})

        self.assertEqual(response.status_code, 400)
        self.assertIn('password', response.json()['details'])

    def test_too_many_tries_are_blocked(self):
        for _ in range(10):
            self.post_json('accounts:login', {'username': 'ali', 'password': 'wrong-pass'})

        response = self.post_json('accounts:login', {'username': 'ali', 'password': PASSWORD})

        self.assertEqual(response.status_code, 429)
