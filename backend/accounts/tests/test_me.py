from accounts.tokens import make_tokens

from .helpers import AuthTestCase


class MeTests(AuthTestCase):
    def setUp(self):
        super().setUp()
        self.ali = self.make_user('ali')
        self.ali.email = 'ali@example.com'
        self.ali.save()
        self.token = make_tokens(self.ali)['access']

    def test_me_shows_my_account(self):
        data = self.get_json('accounts:me', token=self.token).json()

        self.assertEqual(data['username'], 'ali')
        self.assertEqual(data['email'], 'ali@example.com')
        self.assertNotIn('password', data)

    def test_patch_changes_only_the_fields_sent(self):
        response = self.patch_json('accounts:me', {'email': 'new@example.com'}, token=self.token)

        self.assertEqual(response.status_code, 200)
        self.ali.refresh_from_db()
        self.assertEqual(self.ali.email, 'new@example.com')
        self.assertEqual(self.ali.username, 'ali')

    def test_a_taken_username_in_any_case_is_refused(self):
        self.make_user('sara')

        response = self.patch_json('accounts:me', {'username': 'SARA'}, token=self.token)

        self.assertEqual(response.status_code, 400)
        self.assertIn('username', response.json()['details'])

    def test_changing_only_the_case_of_my_username_works(self):
        response = self.patch_json('accounts:me', {'username': 'Ali'}, token=self.token)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['username'], 'Ali')

    def test_an_id_in_the_request_cannot_change_another_user(self):
        sara = self.make_user('sara')

        self.patch_json('accounts:me', {'id': sara.pk, 'email': 'x@example.com'}, token=self.token)

        sara.refresh_from_db()
        self.assertEqual(sara.email, '')
