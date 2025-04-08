from django.contrib import admin
from django.conf.urls.static import static
from django.urls import path, include
from src import settings
from django.conf.urls.i18n import set_language
from django.conf.urls.i18n import i18n_patterns

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('core.urls'), name='core'),
    path('', include('accounts.urls'), name='accounts'),
    path('', include('products.urls'), name='products'),
    path('', include('orders.urls'), name='orders'),

    path('accounts_api/', include('accounts.api.v1.urls'), name='accounts_api'),
    # path('orders_api/', include('orders.api.v1.urls'), name='orders_api'),
    # path('products_api/', include('products.api.v1.urls'), name='products_api'),

    path('login/', include('rest_framework.urls')),

] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

urlpatterns += i18n_patterns(
    path('set-language/', set_language, name='set_language'),
)