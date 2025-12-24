from django.apps import AppConfig
import logging

logger = logging.getLogger(__name__)

class HidaniloConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "hiDanilo"
    
    def ready(self):
        """
        Sinyalleri yükler.
        RAG (Yapay Zeka) indeksi artık burada değil, 
        ilk istek geldiğinde (lazy loading) yüklenecek.
        """
        # Sinyalleri kaydetmek için import et
        import hiDanilo.signals
        
        # --- AŞAĞIDAKİ KISIM SİLİNDİ/YORUMA ALINDI ---
        # Bu kısım veritabanı hatasına sebep oluyordu.
        # RAG servisi views.py içinde çağrıldığında zaten otomatik başlayacaktır.
        
        # import sys
        # if 'runserver' not in sys.argv:
        #     return
            
        # try:
        #     logger.info("🚀 Initializing FAISS index for RAG...")
        #     from hiDanilo.services.rag_service import TurkishRecipeRAG
        #     # rag = TurkishRecipeRAG()  <-- HATA BURADAYDI
        #     logger.info("✅ FAISS index initialized successfully")
        # except Exception as e:
        #     logger.warning(f"⚠️ Could not initialize FAISS index: {e}")