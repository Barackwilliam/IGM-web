from django.contrib.auth.views import LoginView
from django.urls import reverse

from .forms import LoginForm


class LoginPage(LoginView):
    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def get_default_redirect_url(self):
        return reverse("admin:index" if self.request.user.is_staff else "sellers:home")
