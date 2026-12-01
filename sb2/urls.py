"""
URL configuration for sb2 project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from django.shortcuts import redirect
from django.conf import settings
from django.conf.urls.static import static
from apps.main.views import (
    AssetLinksView,
    AppleAppSiteAssociationView,
    DeepLinkFallbackView,
)
from sb2.views import home

urlpatterns = [
    path('', home, name='home'),
    path('accounts/profile/', lambda request: redirect('/admin/')),

    # Mobile app deep link verification endpoints & browser fallbacks
    path('.well-known/assetlinks.json', AssetLinksView.as_view(), name='assetlinks-json'),
    path('.well-known/apple-app-site-association', AppleAppSiteAssociationView.as_view(), name='apple-app-site-association'),
    path('apple-app-site-association', AppleAppSiteAssociationView.as_view(), name='apple-app-site-association-root'),
    path('posts/<str:item_id>', DeepLinkFallbackView.as_view(), {'entity_type': 'posts'}, name='deeplink-fallback-post'),
    path('groups/<str:item_id>', DeepLinkFallbackView.as_view(), {'entity_type': 'groups'}, name='deeplink-fallback-group'),
    path('group-posts/<str:item_id>', DeepLinkFallbackView.as_view(), {'entity_type': 'group-posts'}, name='deeplink-fallback-group-post'),
    path('coaches/<str:item_id>', DeepLinkFallbackView.as_view(), {'entity_type': 'coaches'}, name='deeplink-fallback-coach'),
    path('users/<str:item_id>', DeepLinkFallbackView.as_view(), {'entity_type': 'users'}, name='deeplink-fallback-user'),

    path('admin/', admin.site.urls),
    path('api/v1/accounts/', include('apps.accounts.urls')),
    path('api/v1/finance/', include('apps.finance.urls')),
    path('api/v1/user/', include('apps.user.urls')),
    path('api/v1/users/', include('apps.user.urls')),
    path('api/v1/friends/', include('apps.friends.urls')),
    path('api/v1/groups/', include('apps.groups.urls')),
    path('api/v1/social/', include('apps.social.urls')),
    path('api/v1/coaches/', include('apps.coaches.urls')),
    path('api/v1/main/', include('apps.main.urls')),
    path('api/v1/chat/', include('apps.chat.urls')),
    path('api/v1/dashboard/', include('apps.dashboard.urls')),
    path('api/v1/ai/', include('apps.ai.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

