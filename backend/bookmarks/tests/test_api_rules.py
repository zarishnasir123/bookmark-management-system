"""Rules that every API endpoint follows, checked in one place."""
from django.urls import reverse

from core.testing import ApiTestCase

from .helpers import make_bookmark, make_category, make_tag, make_user

BROKEN_JSON = '{"title": '

# Every endpoint that reads a JSON body: (method, URL name, which kind of thing its id is for).
JSON_BODY_REQUESTS = [
    ('POST', 'accounts:register', None),
    ('POST', 'accounts:login', None),
    ('POST', 'accounts:refresh', None),
    ('POST', 'accounts:logout', None),
    ('PATCH', 'accounts:me', None),
    ('POST', 'accounts:password_change', None),
    ('POST', 'bookmarks:bookmark_list', None),
    ('PUT', 'bookmarks:bookmark_detail', 'bookmark'),
    ('PATCH', 'bookmarks:bookmark_detail', 'bookmark'),
    ('POST', 'bookmarks:category_list', None),
    ('PATCH', 'bookmarks:category_detail', 'category'),
    ('POST', 'bookmarks:tag_list', None),
    ('PATCH', 'bookmarks:tag_detail', 'tag'),
]


class ApiRuleTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        ali = make_user('ali')
        self.log_in_as(ali)
        self.things = {
            'bookmark': make_bookmark(ali),
            'category': make_category(ali),
            'tag': make_tag(ali),
        }

    def url_for(self, url_name, kind):
        if kind is None:
            return reverse(url_name)
        return reverse(url_name, args=[self.things[kind].pk])

    def send(self, method, url, data):
        if method == 'POST':
            return self.post(url, data)
        if method == 'PUT':
            return self.put(url, data)
        return self.patch(url, data)

    def test_broken_json_gets_the_same_clear_400_everywhere(self):
        for method, url_name, kind in JSON_BODY_REQUESTS:
            with self.subTest(method=method, endpoint=url_name):
                response = self.send(method, self.url_for(url_name, kind), BROKEN_JSON)

                self.assertEqual(response.status_code, 400)
                expected = {'error': 'Send a JSON object in the request body.'}
                self.assertEqual(response.json(), expected)

    def test_every_answer_is_json_with_safe_headers(self):
        logged_in = self.get(reverse('bookmarks:bookmark_list'))
        unknown_address = self.get('/api/does-not-exist/')
        wrong_method = self.post(reverse('core:health'), {})
        self.token = None
        guest = self.get(reverse('bookmarks:bookmark_list'))

        for response in [logged_in, unknown_address, wrong_method, guest]:
            with self.subTest(status=response.status_code):
                self.assertEqual(response['Content-Type'], 'application/json')
                # The browser must never guess another type, like HTML, for an answer.
                self.assertEqual(response['X-Content-Type-Options'], 'nosniff')
                # No other site may show the API inside a frame.
                self.assertEqual(response['X-Frame-Options'], 'DENY')
