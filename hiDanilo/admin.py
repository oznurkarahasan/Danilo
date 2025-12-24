from django.contrib import admin
from .models import UserRestriction, SavedRecipe, ChatHistory

@admin.register(UserRestriction)
class UserRestrictionAdmin(admin.ModelAdmin):
    list_display = ['user', 'ingredient_name', 'is_allergy', 'date_added']
    list_filter = ['is_allergy', 'date_added']
    search_fields = ['user__username', 'ingredient_name']

@admin.register(SavedRecipe)
class SavedRecipeAdmin(admin.ModelAdmin):
    list_display = ['user', 'title', 'date_saved']
    list_filter = ['date_saved']
    search_fields = ['user__username', 'title']

@admin.register(ChatHistory)
class ChatHistoryAdmin(admin.ModelAdmin):
    list_display = ['user', 'title', 'date_saved']
    list_filter = ['date_saved']
    search_fields = ['user__username', 'title']
    readonly_fields = ['conversation_data']
