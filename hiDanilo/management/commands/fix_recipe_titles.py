from django.core.management.base import BaseCommand
from hiDanilo.models import TurkishRecipe


class Command(BaseCommand):
    help = "Fix empty recipe titles by extracting from full_text"

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be fixed without actually updating',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        
        # Find recipes with empty titles
        recipes_without_titles = TurkishRecipe.objects.filter(
            title__isnull=True
        ) | TurkishRecipe.objects.filter(title='')
        
        total = recipes_without_titles.count()
        
        if total == 0:
            self.stdout.write(self.style.SUCCESS("✅ Tüm tariflerin başlıkları mevcut!"))
            return
        
        self.stdout.write(self.style.WARNING(f"📝 {total} tarif başlığı düzeltilecek..."))
        
        if dry_run:
            self.stdout.write(self.style.WARNING("🔍 DRY RUN modu - değişiklik yapılmayacak"))
        
        fixed_count = 0
        skipped_count = 0
        
        # Use bulk_update to avoid triggering signals for each save
        recipes_to_update = []
        
        for recipe in recipes_without_titles:
            new_title = None
            
            # Method 1: Extract from full_text format
            # Format: "{title}\n\nIngredients:\n{ingredients}\n\nInstructions:\n{instructions}"
            if recipe.full_text:
                lines = recipe.full_text.split('\n')
                if lines and lines[0].strip():
                    # First line is usually the title
                    potential_title = lines[0].strip()
                    # Check if it looks like a title (not too long, not starting with "Ingredients" or "Instructions")
                    if (len(potential_title) < 200 and 
                        not potential_title.lower().startswith('ingredients') and
                        not potential_title.lower().startswith('instructions') and
                        len(potential_title) > 3):
                        new_title = potential_title[:500]
            
            # Method 2: Extract from instructions (first meaningful line)
            if not new_title and recipe.instructions_text:
                first_line = recipe.instructions_text.split('\n')[0].strip()
                if first_line and len(first_line) > 5 and len(first_line) < 200:
                    new_title = first_line[:500]
            
            # Method 3: Extract from ingredients (first ingredient)
            if not new_title and recipe.ingredients_text:
                first_ingredient = recipe.ingredients_text.split(',')[0].strip()
                if first_ingredient and len(first_ingredient) > 3 and len(first_ingredient) < 200:
                    new_title = first_ingredient[:500]
            
            # Method 4: Use recipe ID as fallback
            if not new_title:
                new_title = f"Tarif #{recipe.id}"
            
            if new_title:
                recipe.title = new_title
                recipes_to_update.append(recipe)
                fixed_count += 1
                
                if fixed_count <= 10:  # Show first 10 examples
                    self.stdout.write(f"  ✅ {recipe.id}: '{new_title[:50]}...'")
            else:
                skipped_count += 1
        
        # Bulk update all recipes at once (bypasses signals)
        if not dry_run and recipes_to_update:
            self.stdout.write(self.style.SUCCESS(f"\n💾 {len(recipes_to_update)} tarif toplu güncelleniyor..."))
            TurkishRecipe.objects.bulk_update(recipes_to_update, ['title'], batch_size=100)
            
            # Refresh FAISS index once at the end
            self.stdout.write(self.style.SUCCESS("🔄 FAISS index yenileniyor..."))
            try:
                from hiDanilo.services.rag_service import TurkishRecipeRAG
                TurkishRecipeRAG.refresh_index()
                self.stdout.write(self.style.SUCCESS("✅ FAISS index başarıyla yenilendi!"))
            except Exception as e:
                self.stdout.write(self.style.ERROR(f"⚠️  FAISS index yenilenemedi: {e}"))
                self.stdout.write(self.style.WARNING("   Sunucuyu yeniden başlattığınızda otomatik yenilenecek."))
        
        self.stdout.write(self.style.SUCCESS("\n" + "=" * 60))
        if dry_run:
            self.stdout.write(self.style.SUCCESS(f"🔍 DRY RUN Sonuçları:"))
        else:
            self.stdout.write(self.style.SUCCESS(f"✅ Düzeltme Sonuçları:"))
        self.stdout.write(self.style.SUCCESS("=" * 60))
        self.stdout.write(f"📊 Toplam: {total}")
        self.stdout.write(f"✅ Düzeltildi: {fixed_count}")
        if skipped_count > 0:
            self.stdout.write(f"⚠️  Atlandı: {skipped_count}")
        
        if dry_run:
            self.stdout.write(self.style.WARNING("\n💡 Gerçekten düzeltmek için --dry-run olmadan çalıştırın:"))
            self.stdout.write(self.style.WARNING("   python manage.py fix_recipe_titles"))
        else:
            self.stdout.write(self.style.SUCCESS("\n✅ Başlıklar başarıyla düzeltildi!"))
            self.stdout.write(self.style.SUCCESS("💡 Kontrol etmek için: python manage.py check_recipes"))

