from django.urls import path
from api.views import demo, health, plan

urlpatterns = [path("api/health", health), path("api/plan", plan), path("api/demo", demo)]
