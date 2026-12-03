from django.urls import path
from . import views

urlpatterns = [
    path('', views.assistant_page, name='ai_assistant'),
    path('chat/', views.assistant_chat_api, name='ai_assistant_chat'),
    path('undo/', views.assistant_undo_api, name='ai_assistant_undo'),
    path('clear/', views.assistant_clear_api, name='ai_assistant_clear'),
    path('insights/', views.assistant_insights_api, name='ai_assistant_insights'),
]
