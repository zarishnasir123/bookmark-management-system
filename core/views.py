from django.views.generic import TemplateView


class HomeView(TemplateView):
    def get_template_names(self):
        if self.request.user.is_authenticated:
            return ['core/home_user.html']
        return ['core/home.html']
