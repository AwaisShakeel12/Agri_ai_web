from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
   
    path('upload', views.upload, name='upload'),
    path('weather', views.weather_alert_view, name='weather'),
    # path('set_city', views.set_city, name='set_city'),
    path('signup', views.signup, name='signup'),
    path('login', views.login, name='login'),
    path('logout', views.logout, name='logout'),
    path('chat', views.chat, name='chat'),

]