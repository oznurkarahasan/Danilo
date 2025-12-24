from django.urls import path
from django.views.generic import TemplateView
from .views import PizzaModeAPIView

urlpatterns = [
    path("make/", PizzaModeAPIView.as_view(), name="pizza-mode"),
    path("page/", TemplateView.as_view(template_name="pizza.html"), name="pizza-page"),
    #path("test-session/", test_session, name="test-session"),  # ⚡ virgül önemli
]
