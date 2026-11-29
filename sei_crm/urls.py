from django.contrib import admin
from django.urls import path, include, re_path
from django.conf import settings
from django.conf.urls.static import static
from django.shortcuts import render


def custom_404_view(request, exception=None):
    return render(request, '404.html', status=404)


def custom_403_view(request, exception=None):
    return render(request, '403.html', status=403)


def custom_500_view(request):
    return render(request, '500.html', status=500)


handler404 = custom_404_view
handler403 = custom_403_view
handler500 = custom_500_view

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('crm.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

# Render SEI custom 404 page for unmatched routes even when DEBUG=True
urlpatterns += [
    re_path(r'^.*$', custom_404_view),
]
