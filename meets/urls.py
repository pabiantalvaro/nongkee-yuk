from django.contrib.auth import views as auth_views
from django.urls import path

from . import desktop_api, views

app_name = 'meets'

urlpatterns = [
    path('', views.home, name='home'),
    path('profile/', views.profile_page, name='profile'),
    path('friends/', views.friends_view, name='friends'),
    path('friends/action/', views.friends_action, name='friends_action'),
    path('friends/<int:pk>/', views.friend_detail, name='friend_detail'),
    path('my-meets/', views.home, {'page': 'mine'}, name='mine'),
    path('rooms/', views.home, {'page': 'rooms_page'}, name='rooms_page'),
    path('rooms/options/', views.rooms, name='room_options'),
    path('meets/create/', views.create, name='create'),
    path('meets/<int:pk>/', views.detail, name='detail'),
    path('meets/<int:pk>/edit/', views.edit_meet, name='edit_meet'),
    path('meets/<int:pk>/action/', views.act, name='act'),
    # Shared Desktop Tkinter API (nongkee-desktop)
    path('api/state/', desktop_api.state, name='desktop_state'),
    path('api/account/<str:action>/', desktop_api.account, name='desktop_account'),
    # Auth (Password-only; Google OAuth discontinued)
    path('login/', auth_views.LoginView.as_view(template_name='meets/auth.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('signup/', views.signup, name='signup'),
]
