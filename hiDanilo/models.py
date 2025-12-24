from django.db import models
from django.conf import settings
from django.utils import timezone

# -----------------------------------------------------------
# 1. Kısıtlamalar Modeli (Hafıza Yönetimi için Kalıcı Veri)
# -----------------------------------------------------------
class UserRestriction(models.Model):
    """
    Kullanıcının kalıcı alerjilerini ve sevmediği malzemeleri tutar.
    Bu kısıtlamalar, her tarif isteğinde System Prompt ile AI'a gönderilir.
    """
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, 
        on_delete=models.CASCADE, 
        related_name='restrictions',
        verbose_name="Kullanıcı"
    )
    ingredient_name = models.CharField(
        max_length=100, 
        verbose_name="Malzeme Adı"
    )
    is_allergy = models.BooleanField(
        default=False, 
        verbose_name="Alerji mi?"
    )
    is_active = models.BooleanField(
        default=True,
        verbose_name="Aktif mi?"
    )
    date_added = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        # Bir kullanıcının aynı malzemeyi iki kez eklemesini engeller
        unique_together = ('user', 'ingredient_name')
        verbose_name = "Kullanıcı Kısıtlaması"
        verbose_name_plural = "Kullanıcı Kısıtlamaları"
        
    def __str__(self):
        tip = "Alerji" if self.is_allergy else "Sevmediği"
        return f"{self.user.username}: {self.ingredient_name} ({tip})"


# -----------------------------------------------------------
# 2. Kaydedilmiş Tarifler Modeli (Farklı Sohbetlerden Kaydedilenler)
# -----------------------------------------------------------
class SavedRecipe(models.Model):
    """
    Kullanıcının beğenip kaydettiği tamamlanmış tarifleri tutar.
    """
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, 
        on_delete=models.CASCADE,
        related_name='saved_recipes',
        verbose_name="Kullanıcı"
    )
    title = models.CharField(
        max_length=255, 
        verbose_name="Tarif Başlığı"
    )
    # Tarif içeriği (malzemeler, adımlar) genellikle AI'dan Markdown formatında gelir.
    recipe_content = models.TextField(
        verbose_name="Tarif İçeriği (Markdown)"
    )
    user_notes = models.JSONField(
        default=list,
        blank=True,
        verbose_name="Kullanıcı Notları (Liste)"
    )
    date_saved = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        ordering = ['-date_saved']
        verbose_name = "Kaydedilmiş Tarif"
        verbose_name_plural = "Kaydedilmiş Tarifler"
        
    def __str__(self):
        return f"{self.user.username} - {self.title}"


# -----------------------------------------------------------
# 3. Sohbet Geçmişi Modeli (İstenirse Kaydedilen Diyaloglar)
# -----------------------------------------------------------
class ChatHistory(models.Model):
    """
    Kullanıcının kaydetmek istediği tüm sohbet diyaloglarını (context) tutar.
    """
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, 
        on_delete=models.CASCADE,
        related_name='chat_history',
        verbose_name="Kullanıcı"
    )
    title = models.CharField(
        max_length=255, 
        default="Kaydedilmiş Sohbet",
        verbose_name="Sohbet Başlığı"
    )
    # Konuşmanın tamamını (messages listesi) JSON formatında saklayabiliriz.
    conversation_data = models.JSONField( 
        verbose_name="Diyalog Verisi (JSON)"
    )
    date_saved = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        ordering = ['-date_saved']
        verbose_name = "Sohbet Geçmişi"
        verbose_name_plural = "Sohbet Geçmişleri"
        
    def __str__(self):
        return f"{self.user.username} - {self.title}"

class TurkishRecipe(models.Model):
    title = models.CharField(max_length=500, db_index=True)
    full_text = models.TextField()
    ingredients_text = models.TextField(blank=True)
    instructions_text = models.TextField(blank=True)
    embedding_blob = models.BinaryField(null=True, blank=True)  # serialized numpy float32
    source_url = models.URLField(blank=True)
    category = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Türkçe Tarif"
        verbose_name_plural = "Türkçe Tarifler"
        indexes = [models.Index(fields=['title'])]