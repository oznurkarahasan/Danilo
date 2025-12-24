from django.core.management.base import BaseCommand
from datasets import load_dataset
from hiDanilo.models import TurkishRecipe
from hiDanilo.services.rag_service import TurkishRecipeRAG
import numpy as np

class Command(BaseCommand):
    help = "Load Turkish recipes from HuggingFace dataset and generate embeddings"

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=1000,
                            help="Load first N recipes for testing")

    def handle(self, *args, **options):
        limit = options["limit"]

        self.stdout.write(self.style.SUCCESS(f"Loading dataset..."))
        ds = load_dataset("mertbozkurt/turkish-recipe")

        # Dataset mapping
        data = ds["train"]

        if not limit:
            data = data.select(range(8000))

        rag = TurkishRecipeRAG()

        count = 0
        total = min(limit, len(data))
        self.stdout.write(self.style.SUCCESS(f"Processing {total} records..."))

        for item in data:
            if count >= limit:
                break

            # Try multiple possible field names for title
            title = (item.get("Title") or item.get("title") or item.get("Name") or 
                    item.get("name") or item.get("Recipe") or item.get("recipe") or "")
            
            ingredients = item.get("Ingredients") or item.get("ingredients") or ""
            instructions = item.get("Instructions") or item.get("instructions") or ""
            
            # If title is still empty, try to extract from instructions or ingredients
            if not title or title.strip() == "":
                # Try to get first meaningful line as title
                if instructions:
                    first_line = instructions.split('\n')[0].strip()
                    if first_line and len(first_line) > 5:
                        title = first_line[:100]
                elif ingredients:
                    # Try first ingredient as title
                    first_ingredient = ingredients.split(',')[0].strip()
                    if first_ingredient and len(first_ingredient) > 3:
                        title = first_ingredient[:100]
                
                # Last resort: use a generic title
                if not title or title.strip() == "":
                    title = f"Tarif #{count + 1}"

            full_text = f"{title}\n\nIngredients:\n{ingredients}\n\nInstructions:\n{instructions}"

            # Embed full text
            embedding_vector = rag.embed_text(full_text)
            embedding_blob = embedding_vector.tobytes()

            # Save to database
            TurkishRecipe.objects.create(
                title=title[:500] if title else f"Tarif #{count + 1}",
                full_text=full_text,
                ingredients_text=ingredients,
                instructions_text=instructions,
                embedding_blob=embedding_blob,
                source_url=item.get("URL", ""),
                category=item.get("Category", "")
            )

            count += 1

            if count % 50 == 0:
                self.stdout.write(self.style.WARNING(f"{count}/{total} loaded..."))

        self.stdout.write(self.style.SUCCESS(f"Done! {count} recipes loaded."))
