
from django.urls import path
from . import views

urlpatterns = [
    path('', views.landing_page, name='home'),
    path('chatbot/', views.chatbot_view, name='chatbot'),
    path('translate/', views.translate, name='translate'),
    path('speak/', views.speak, name='speak'),
    path('login/', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('logout/', views.logout_view, name='logout'),
    path('contact/', views.contact_view, name='contact'),
    
    # Admin Dashboard URLs
    path('admin-dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('manage-users/', views.manage_users, name='manage_users'),
    path('add-user/', views.add_user, name='add_user'),
    path('delete-user/<int:user_id>/', views.delete_user, name='delete_user'),
    path('view-database/', views.view_database, name='view_database'),
]

