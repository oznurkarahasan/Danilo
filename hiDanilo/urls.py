from django.urls import path
from .views import (
    AssistantChatAPIView,
    AssistantChatStreamAPIView,
    UserRestrictionListCreateAPIView,
    UserRestrictionRetrieveDestroyAPIView,
    UserRestrictionToggleAPIView,
    SavedRecipeListCreateAPIView,
    SavedRecipeRetrieveDestroyAPIView,
    SavedRecipeAddNoteAPIView,
    SavedRecipeDeleteNoteAPIView,
    AudioToTextAPIView,
    AnonymousChatAPIView,
    TextToAudioAPIView,
    UserRegisterAPIView,
    ChatHistoryListAPIView,
    ChatHistoryRetrieveDestroyAPIView,
    UserProfileUpdateAPIView,
    UserDeleteAPIView,
)

urlpatterns = [
    # GİRİŞ YAPAN KULLANICILAR
    path('chat/', AssistantChatAPIView.as_view(), name='assistant-chat'),
    path('chat/stream/', AssistantChatStreamAPIView.as_view(), name='assistant-chat-stream'),

    # MİSAFİR KULLANICILAR
    path('chat/anonymous/', AnonymousChatAPIView.as_view(), name='anonymous-chat'),
    path('audio-to-text/', AudioToTextAPIView.as_view(), name='audio-to-text'),
    path('text-to-audio/', TextToAudioAPIView.as_view(), name='text-to-audio'),

    path('restrictions/', UserRestrictionListCreateAPIView.as_view(), name='restriction-list-create'),
    path('restrictions/<int:pk>/', UserRestrictionRetrieveDestroyAPIView.as_view(), name='restriction-detail-destroy'),
    path('restrictions/<int:pk>/toggle/', UserRestrictionToggleAPIView.as_view(), name='restriction-toggle'),

    path('saved-recipes/', SavedRecipeListCreateAPIView.as_view(), name='saved-recipe-list-create'),
    path('saved-recipes/<int:pk>/', SavedRecipeRetrieveDestroyAPIView.as_view(), name='saved-recipe-detail-destroy'),
    path('saved-recipes/<int:pk>/add-note/', SavedRecipeAddNoteAPIView.as_view(), name='saved-recipe-add-note'),
    path('saved-recipes/<int:pk>/delete-note/', SavedRecipeDeleteNoteAPIView.as_view(), name='saved-recipe-delete-note'),

    # Sohbet geçmişi
    path('saved-chats/', ChatHistoryListAPIView.as_view(), name='chat-history-list'),
    path('saved-chats/<int:pk>/', ChatHistoryRetrieveDestroyAPIView.as_view(), name='chat-history-detail'),

    # Kullanıcı kaydı
    path('auth/register/', UserRegisterAPIView.as_view(), name='user-register'),
    
    # Kullanıcı Ayarları
    path('auth/update-profile/', UserProfileUpdateAPIView.as_view(), name='user-update-profile'),
    path('auth/delete-account/', UserDeleteAPIView.as_view(), name='user-delete-account'),
]
