from rest_framework import serializers
from .models import UserRestriction, SavedRecipe, ChatHistory

# -----------------------------------------------------------
# Kısıtlama Serileştiricileri
# -----------------------------------------------------------
class UserRestrictionSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserRestriction
        fields = ['id', 'ingredient_name', 'is_allergy', 'is_active', 'date_added']
        read_only_fields = ['id', 'date_added']

# -----------------------------------------------------------
# Kaydedilmiş Tarif Serileştiricileri
# -----------------------------------------------------------
class SavedRecipeSerializer(serializers.ModelSerializer):
    class Meta:
        model = SavedRecipe
        fields = ['id', 'title', 'recipe_content', 'user_notes', 'date_saved']
        read_only_fields = ['id', 'date_saved']

# -----------------------------------------------------------
# Sohbet Geçmişi Serileştiricileri
# -----------------------------------------------------------
class ChatHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ChatHistory
        fields = ['id', 'title', 'conversation_data', 'date_saved']
        read_only_fields = ['id', 'date_saved']

# -----------------------------------------------------------
# Mutfak Asistanı Giriş/Çıkış Serileştiricisi
# -----------------------------------------------------------
class AssistantRequestSerializer(serializers.Serializer):
    """Kullanıcının AI'a göndereceği istek için."""
    # Sesin metne çevrilmiş hali veya direkt metin girişi
    prompt = serializers.CharField(max_length=4096) 
    # Geçici bağlamı tutmak için (JSON formatında liste)
    context = serializers.JSONField(required=False, default=list) 

class AssistantResponseSerializer(serializers.Serializer):
    """AI'dan gelecek yanıt için."""
    response = serializers.CharField()
    # Güncellenmiş sohbet bağlamını geri göndermek için
    new_context = serializers.JSONField()
    # GPT'nin bir fonksiyon çağırdığı durumda (örn: kısıtlamaları kaydet)
    function_call = serializers.JSONField(required=False)
    # Sohbet ID'si (yeni oluşturulmuşsa)
    chat_id = serializers.IntegerField(required=False)