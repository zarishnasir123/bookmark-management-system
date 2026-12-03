from accounts.tokens import make_tokens

from .helpers import AuthTestCase


class LogoutTests(AuthTestCase):
    def setUp(self):
        super().setUp()
        self.tokens = make_tokens(self.make_user('ali'))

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

        self.post_json(
            'accounts:logout', {'refresh': saras_tokens['refresh']}, token=self.tokens['access']
        )

        # Ali's logout must not log Sara out: Sara's refresh token still works.
        response = self.post_json('accounts:refresh', {'refresh': saras_tokens['refresh']})
        self.assertEqual(response.status_code, 200)
