from django.urls import path
from .views import BenchmarksView, HealthView, RunMandelbrotView

urlpatterns = [
    path("health/", HealthView.as_view(), name="health"),
    path("benchmarks/", BenchmarksView.as_view(), name="benchmarks"),
    path("run/", RunMandelbrotView.as_view(), name="run-mandelbrot"),
]
