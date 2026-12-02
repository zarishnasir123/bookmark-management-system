from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse


class HomePageTests(TestCase):
    """The home page shows the right layout for guests and for logged-in users."""

    def test_guest_sees_the_welcome_page(self):
        response = self.client.get(reverse('core:home'))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'core/home.html')
        self.assertTemplateUsed(response, 'core/layouts/public.html')
        self.assertContains(response, 'Create account')
        self.assertNotContains(response, 'id="sidebar"')

    def test_logged_in_user_sees_the_sidebar_layout(self):
        user = get_user_model().objects.create_user(username='ali_dev')
        self.client.force_login(user)

        response = self.client.get(reverse('core:home'))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'core/home_user.html')
        self.assertTemplateUsed(response, 'core/layouts/app.html')
        self.assertContains(response, 'id="sidebar"')
        self.assertContains(response, 'ali_dev')

    def test_pages_load_the_tailwind_stylesheet(self):
        response = self.client.get(reverse('core:home'))

        self.assertContains(response, '/static/core/css/app.css')
