from django.contrib.auth import get_user_model
from django.test import Client, RequestFactory, SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from .api import read_json


class HealthTests(TestCase):
    def test_health_answers_with_json(self):
        response = self.client.get(reverse('core:health'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'status': 'ok'})

    def test_health_refuses_post_with_a_json_error(self):
        response = self.client.post(reverse('core:health'))

        self.assertEqual(response.status_code, 405)
        self.assertEqual(response.json(), {'error': 'POST is not allowed here.'})
        self.assertEqual(response['Allow'], 'GET')

    def test_api_views_need_no_csrf_token(self):
        client = Client(enforce_csrf_checks=True)

        response = client.post(reverse('core:health'))

        # 405 means the request reached our view. A CSRF block would be 403.
        self.assertEqual(response.status_code, 405)

    def test_api_rejects_browser_only_authentication_under_a_url_prefix(self):
        user = get_user_model().objects.create_user(username='reader')
        self.client.force_login(user)
        response = self.client.get(reverse('accounts:me'), SCRIPT_NAME='/workspace')
        self.assertEqual(response.status_code, 401)


class ErrorTests(TestCase):
    def test_unknown_address_answers_with_json_404(self):
        response = self.client.get('/api/does-not-exist/')

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json(), {'error': 'Not found.'})


class ReadJsonTests(SimpleTestCase):
    def make_request(self, body):
        return RequestFactory().post('/', data=body, content_type='application/json')

    def test_a_json_object_is_read(self):
        request = self.make_request('{"title": "Django"}')
        self.assertEqual(read_json(request), {'title': 'Django'})

    def test_an_empty_body_gives_an_empty_dict(self):
        self.assertEqual(read_json(self.make_request('')), {})

    def test_broken_json_gives_none(self):
        self.assertIsNone(read_json(self.make_request('{"title": ')))

    def test_json_that_is_not_an_object_gives_none(self):
        self.assertIsNone(read_json(self.make_request('[1, 2, 3]')))


@override_settings(CORS_ALLOWED_ORIGINS=['http://localhost:5173'])
class CorsTests(TestCase):
    def test_allowed_frontend_gets_the_cors_header(self):
        response = self.client.get(reverse('core:health'), HTTP_ORIGIN='http://localhost:5173')

        self.assertEqual(response['Access-Control-Allow-Origin'], 'http://localhost:5173')

    def test_unknown_address_gets_no_cors_header(self):
        response = self.client.get(reverse('core:health'), HTTP_ORIGIN='https://evil.example.com')

        self.assertNotIn('Access-Control-Allow-Origin', response)
