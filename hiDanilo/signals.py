# hiDanilo/signals.py
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from hiDanilo.models import TurkishRecipe
import logging

logger = logging.getLogger(__name__)


@receiver(post_save, sender=TurkishRecipe)
def refresh_faiss_index_on_save(sender, instance, created, **kwargs):
    """
    Refresh FAISS index when a new recipe is added or updated.
    This ensures the index stays up-to-date automatically.
    """
    if instance.embedding_blob:
        try:
            from hiDanilo.services.rag_service import TurkishRecipeRAG
            logger.info(f"🔄 Refreshing FAISS index after {'creating' if created else 'updating'} recipe: {instance.title}")
            TurkishRecipeRAG.refresh_index()
        except Exception as e:
            logger.error(f"❌ Failed to refresh FAISS index: {e}")


@receiver(post_delete, sender=TurkishRecipe)
def refresh_faiss_index_on_delete(sender, instance, **kwargs):
    """
    Refresh FAISS index when a recipe is deleted.
    """
    try:
        from hiDanilo.services.rag_service import TurkishRecipeRAG
        logger.info(f"🔄 Refreshing FAISS index after deleting recipe: {instance.title}")
        TurkishRecipeRAG.refresh_index()
    except Exception as e:
        logger.error(f"❌ Failed to refresh FAISS index: {e}")
