from django.contrib import admin
from django.conf.urls.static import static
from django.urls import path, include
from src import settings


urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('customers.urls'), name='customers'),
    path('', include('products.urls'), name='products'),
    path('', include('orders.urls'), name='orders'),
    # path('accounts_api/', include('accounts.api.v1.urls'), name='accounts_api'),
    # path('login/', include('rest_framework.urls')),

]
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)