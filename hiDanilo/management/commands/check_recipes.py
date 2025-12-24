from django.core.management.base import BaseCommand
from hiDanilo.models import TurkishRecipe
from hiDanilo.services.rag_service import TurkishRecipeRAG


class Command(BaseCommand):
    help = "Check if Turkish recipes are loaded in database and RAG status"

    def handle(self, *args, **options):
        # Check total recipes
        total_recipes = TurkishRecipe.objects.count()
        recipes_with_embeddings = TurkishRecipe.objects.exclude(embedding_blob__isnull=True).count()
        recipes_without_embeddings = TurkishRecipe.objects.filter(embedding_blob__isnull=True).count()
        
        self.stdout.write(self.style.SUCCESS("=" * 60))
        self.stdout.write(self.style.SUCCESS("📊 TARİF VERİTABANI DURUMU"))
        self.stdout.write(self.style.SUCCESS("=" * 60))
        
        self.stdout.write(f"\n📝 Toplam Tarif Sayısı: {total_recipes}")
        self.stdout.write(f"✅ Embedding'li Tarifler: {recipes_with_embeddings}")
        self.stdout.write(f"⚠️  Embedding'siz Tarifler: {recipes_without_embeddings}")
        
        if total_recipes == 0:
            self.stdout.write(self.style.ERROR("\n❌ VERİTABANINDA TARİF YOK!"))
            self.stdout.write(self.style.WARNING("\n💡 Tarifleri yüklemek için:"))
            self.stdout.write(self.style.WARNING("   python manage.py load_turkish_recipes_rag --limit 1000"))
        elif recipes_with_embeddings == 0:
            self.stdout.write(self.style.ERROR("\n⚠️  TARİFLER VAR AMA EMBEDDING YOK!"))
            self.stdout.write(self.style.WARNING("   RAG çalışmayacak. Tarifleri yeniden yükleyin."))
        else:
            self.stdout.write(self.style.SUCCESS(f"\n✅ {recipes_with_embeddings} tarif RAG için hazır!"))
        
        # Check RAG status
        self.stdout.write(self.style.SUCCESS("\n" + "=" * 60))
        self.stdout.write(self.style.SUCCESS("🔍 RAG SİSTEMİ DURUMU"))
        self.stdout.write(self.style.SUCCESS("=" * 60))
        
        try:
            rag = TurkishRecipeRAG()
            
            if TurkishRecipeRAG._faiss_index is None:
                self.stdout.write(self.style.ERROR("\n❌ FAISS index başlatılmamış!"))
                self.stdout.write(self.style.WARNING("   Sunucuyu yeniden başlatın veya RAG'i manuel başlatın."))
            else:
                index_size = TurkishRecipeRAG._faiss_index.ntotal if hasattr(TurkishRecipeRAG._faiss_index, 'ntotal') else "Bilinmiyor"
                self.stdout.write(self.style.SUCCESS(f"\n✅ FAISS index aktif"))
                self.stdout.write(self.style.SUCCESS(f"📊 Index boyutu: {index_size} tarif"))
                self.stdout.write(self.style.SUCCESS(f"📐 Embedding boyutu: {TurkishRecipeRAG._embedding_dim}"))
                
                # Test search
                if recipes_with_embeddings > 0:
                    self.stdout.write(self.style.SUCCESS("\n🧪 Test araması yapılıyor..."))
                    test_results = rag.search_similar_recipes("menemen", top_k=3)
                    if test_results:
                        self.stdout.write(self.style.SUCCESS(f"✅ Test başarılı! {len(test_results)} sonuç bulundu."))
                        for i, result in enumerate(test_results[:3], 1):
                            title = result['recipe'].title or "(Başlık yok)"
                            self.stdout.write(f"   {i}. {title} (skor: {result['score']:.2f})")
                    else:
                        self.stdout.write(self.style.ERROR("❌ Test araması sonuç döndürmedi!"))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"\n❌ RAG kontrolü hatası: {e}"))
        
        # Show sample recipes
        if total_recipes > 0:
            self.stdout.write(self.style.SUCCESS("\n" + "=" * 60))
            self.stdout.write(self.style.SUCCESS("📋 ÖRNEK TARİFLER"))
            self.stdout.write(self.style.SUCCESS("=" * 60))
            
            sample_recipes = TurkishRecipe.objects.all()[:5]
            for i, recipe in enumerate(sample_recipes, 1):
                has_embedding = "✅" if recipe.embedding_blob else "❌"
                title = recipe.title or "(Başlık yok)"
                title_preview = title[:50] + "..." if len(title) > 50 else title
                self.stdout.write(f"\n{i}. {has_embedding} {title_preview}")
                if recipe.category:
                    self.stdout.write(f"   Kategori: {recipe.category}")
                # Check if title is empty
                if not recipe.title or recipe.title.strip() == "":
                    self.stdout.write(self.style.WARNING(f"   ⚠️  Bu tarifin başlığı boş!"))
                    # Show first 100 chars of full_text as preview
                    if recipe.full_text:
                        preview = recipe.full_text[:100].replace('\n', ' ')
                        self.stdout.write(f"   Önizleme: {preview}...")
        
        self.stdout.write(self.style.SUCCESS("\n" + "=" * 60))

