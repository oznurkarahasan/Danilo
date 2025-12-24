import json
import requests    
import random      
import os           
from .rag_service import TurkishRecipeRAG
from typing import Dict, List, Optional 

from django.conf import settings 

SPOONACULAR_API_KEY = getattr(settings, "SPOONACULAR_API_KEY", None)

from ..models import UserRestriction, SavedRecipe

def handle_manage_restrictions(action: str, user, ingredient: str = None):
    """Kısıtlama yönetimi fonksiyon çağrısını işler."""
    
    # Misafir kontrolü
    if user is None or not user.is_authenticated:
        return "Bu işlem (Kısıtlama Yönetimi), sadece giriş yapmış kullanıcılar için geçerlidir. Lütfen kayıt olun veya giriş yapın."
    
    if action == "list":
        restrictions = UserRestriction.objects.filter(user=user)
        if not restrictions.exists():
            return "Şu anda kayıtlı hiçbir kısıtlamanız bulunmamaktadır."
            
        list_output = []
        for r in restrictions:
            tip = "Alerji" if r.is_allergy else "Sevmediği"
            list_output.append(f"- {r.ingredient_name} ({tip})")
            
        return "Kayıtlı Kısıtlamalarınız:\n" + "\n".join(list_output)

    elif action == "add":
        if not ingredient:
            return "Hangi malzemeyi ekleyeceğinizi belirtmelisiniz."
        
        # Basitçe sevmediği olarak ekle
        restriction, created = UserRestriction.objects.get_or_create(
            user=user,
            ingredient_name=ingredient.lower(),
            defaults={'is_allergy': False} 
        )
        if created:
            return f"'{ingredient}' malzeme listenize başarıyla eklendi."
        else:
            return f"'{ingredient}' zaten kısıtlama listenizde mevcut."
            
    elif action == "remove":
        if not ingredient:
            return "Hangi malzemeyi listeden çıkaracağınızı belirtmelisiniz."
            
        deleted_count, _ = UserRestriction.objects.filter(
            user=user, 
            ingredient_name=ingredient.lower()
        ).delete()
        
        if deleted_count > 0:
            return f"'{ingredient}' kısıtlama listenizden başarıyla çıkarıldı."
        else:
            return f"'{ingredient}' kısıtlama listenizde bulunamadı."
    
    elif action == "deactivate":
        if not ingredient:
            return "Hangi malzemeyi pasif hale getireceğinizi belirtmelisiniz."
        
        try:
            restriction = UserRestriction.objects.get(
                user=user,
                ingredient_name=ingredient.lower()
            )
            restriction.is_active = False
            restriction.save()
            return f"'{ingredient}' başarıyla pasif hale getirildi. Kısıtlamalarda kalıyor ama tarif verirken sorun yaratmayacak."
        except UserRestriction.DoesNotExist:
            return f"'{ingredient}' kısıtlama listenizde bulunamadı."
    
    elif action == "activate":
        if not ingredient:
            return "Hangi malzemeyi aktif hale getireceğinizi belirtmelisiniz."
        
        try:
            restriction = UserRestriction.objects.get(
                user=user,
                ingredient_name=ingredient.lower()
            )
            restriction.is_active = True
            restriction.save()
            return f"'{ingredient}' başarıyla aktif hale getirildi. Artık bu malzeme içeren tarifler önerilmeyecek."
        except UserRestriction.DoesNotExist:
            return f"'{ingredient}' kısıtlama listenizde bulunamadı."
    
    return "Geçersiz kısıtlama yönetim aksiyonu."

def handle_restriction_choice(choice: str, ingredient: str, user, recipe_name: str = None):
    """
    Kullanıcının kısıtlama seçimini işler.
    choice: "remove" (kısıtlamalardan çıkar), "deactivate" (pasifleştir), "keep" (kalsın, alternatif öner)
    """
    # Misafir kontrolü
    if user is None or not user.is_authenticated:
        return "Bu işlem sadece giriş yapmış kullanıcılar için geçerlidir. Lütfen kayıt olun veya giriş yapın."
    
    if not ingredient:
        return "Hangi malzeme için işlem yapılacağını belirtmelisiniz."
    
    try:
        restriction = UserRestriction.objects.get(
            user=user,
            ingredient_name=ingredient.lower()
        )
    except UserRestriction.DoesNotExist:
        return f"'{ingredient}' kısıtlama listenizde bulunamadı."
    
    if choice == "remove":
        # Ürünü tamamen kısıtlamalardan çıkar
        restriction.delete()
        return json.dumps({
            "status": "success",
            "message": f"'{ingredient}' kısıtlama listenizden başarıyla çıkarıldı. Tarif verilebilir.",
            "action": "removed",
            "recipe_name": recipe_name
        })
    
    elif choice == "deactivate":
        # Ürünü pasifleştir (kısıtlamalarda kalır ama pasif)
        restriction.is_active = False
        restriction.save()
        return json.dumps({
            "status": "success",
            "message": f"'{ingredient}' pasifleştirildi. Kısıtlamalarda kalıyor ama tarif verirken sorun yaratmayacak. Tarif verilebilir.",
            "action": "deactivated",
            "recipe_name": recipe_name
        })
    
    elif choice == "keep":
        # Ürün kısıtlamalarda kalır, alternatif tarifler önerilir
        return json.dumps({
            "status": "keep",
            "message": f"'{ingredient}' kısıtlamalarda kalıyor. Alternatif tarifler önerilecek.",
            "action": "kept",
            "recipe_name": recipe_name,
            "violating_ingredient": ingredient
        })
    
    else:
        return json.dumps({
            "status": "error",
            "message": f"Geçersiz seçim: {choice}. Lütfen 'remove', 'deactivate' veya 'keep' seçeneklerinden birini kullanın."
        })


def handle_manage_saved_content(action: str, user, last_recipe_content: str = None):
    """Kaydedilmiş içerik yönetimi fonksiyon çağrısını işler."""
    
    if action == "list_recipes":
        # list_recipes için last_recipe_content parametresine ihtiyaç yok
        recipes = SavedRecipe.objects.filter(user=user).order_by('-date_saved')[:10]  # Son 10 tarifi listele
        if not recipes.exists():
            return "Henüz kaydedilmiş hiçbir tarifiniz bulunmamaktadır. Tarif kaydetmek için önce bir tarif isteyin ve ardından 'bu tarifi kaydet' deyin."
            
        list_output = []
        for r in recipes:
            date_str = r.date_saved.strftime('%Y-%m-%d %H:%M')
            list_output.append(f"📖 {r.title}\n   📅 Kaydetme: {date_str}")
        
        header = f"🍽️ Kaydedilmiş Tarifleriniz ({len(recipes)} adet):\n\n"
        return header + "\n\n".join(list_output)

    elif action == "save_recipe":
        if not last_recipe_content:
            return "❌ Kaydedilecek geçerli bir tarif bulunamadı. Lütfen önce bir tarif isteyin."
        
        # Tarif başlığını içerikten çıkarmaya çalış
        lines = last_recipe_content.splitlines()
        title = None
        for line in lines[:5]:  # İlk 5 satırda başlık ara
            line = line.strip()
            if line and len(line) < 100 and not line.startswith(('Malzemeler', 'Yapılışı', 'Adımlar', 'Ingredients', 'Instructions')):
                # Markdown başlık işaretlerini temizle
                title = line.replace('#', '').replace('*', '').replace('**', '').strip()
                if title:
                    break
        
        if not title:
            title = f"Tarif - {lines[0][:50] if lines else 'Yeni Tarif'}..."
        
        # Başlık çok uzunsa kısalt
        if len(title) > 200:
            title = title[:200] + "..."
        
        SavedRecipe.objects.create(
            user=user,
            title=title,
            recipe_content=last_recipe_content
        )
        return f"✅ '{title}' adıyla tarifiniz başarıyla kaydedildi! Kaydedilen tariflerinizi görmek için 'kaydedilen tariflerimi göster' deyin."
        
    # Diğer aksiyonlar (list_chats, save_chat) benzer şekilde uygulanabilir.
    
    return "Geçersiz kayıt yönetimi aksiyonu."


def handle_check_restrictions(recipe_name: str, user, restrictions, recipe_content: str = None):
    """
    Tarif adını ve içeriğini kontrol eden fonksiyon.
    Eğer kısıtlı malzeme varsa 'violation' döner ve kullanıcıya seçenekler sunulur.
    """
    # Misafir veya kısıtlama yoksa
    if user is None or not user.is_authenticated or not restrictions:
        return json.dumps({
            "status": "ok",
            "message": "Kısıtlama yok, tarife devam ediliyor.",
            "recipe_content": recipe_content
        })

    # Sadece aktif kısıtlamaları kontrol et
    active_restrictions = [r for r in restrictions if r.is_active]
    if not active_restrictions:
        return json.dumps({
            "status": "ok",
            "message": "Aktif kısıtlama yok, tarife devam ediliyor.",
            "recipe_content": recipe_content
        })

    # Başlık ve içerik
    text_to_check = recipe_name.lower().strip()
    if recipe_content:
        text_to_check += " " + recipe_content.lower().strip()
    
    # Kısıtlı malzemeler (sadece aktif olanlar)
    restricted_ingredients = [r.ingredient_name.lower().strip() for r in active_restrictions]
    
    # Tarif içeriğinde kısıtlı malzemeleri kontrol et
    found_violations = []
    for ingredient in restricted_ingredients:
        # Daha iyi eşleşme için kelime sınırları kullan (basit yaklaşım)
        # "domates" hem "domates" hem de "domatesli" içinde geçer
        if ingredient in text_to_check:
            # Orijinal ismi bul (büyük/küçük harf duyarlılığı için)
            original_name = next((r.ingredient_name for r in active_restrictions 
                                if r.ingredient_name.lower().strip() == ingredient), ingredient)
            found_violations.append(original_name)

    # Eğer kısıtlı malzeme bulunduysa violation döndür
    if found_violations:
        return json.dumps({
            "status": "violation",
            "message": f"Bu tarifte kısıtlama listenizde bulunan malzemeler var: {', '.join(found_violations)}",
            "violating_ingredients": found_violations,
            "recipe_name": recipe_name,
            "recipe_content": recipe_content
        })
    
    # Kısıtlama yok, tarife devam edilebilir
    return json.dumps({
        "status": "ok",
        "message": "Kısıtlama kontrolü başarılı, tarife devam ediliyor.",
        "recipe_content": recipe_content
    })



def search_recipes(ingredients: str, diet_type: Optional[str] = None) -> Dict:
    """Search for detailed recipes with cooking instructions."""
    if not SPOONACULAR_API_KEY:
        return {"error": "Spoonacular API key not found"}
    
    url = "https://api.spoonacular.com/recipes/findByIngredients"
    params = {
        "apiKey": SPOONACULAR_API_KEY,
        "ingredients": ingredients,
        "number": 5,
        "ranking": 2,
        "ignorePantry": True
    }
    if diet_type:
        params["diet"] = diet_type
    
    try:
        response = requests.get(url, params=params, timeout=15)
        response.raise_for_status()
        recipes = response.json()
        
        detailed_recipes = []
        for recipe in recipes[:3]:
            detail_url = f"https://api.spoonacular.com/recipes/{recipe['id']}/information"
            detail_response = requests.get(detail_url, params={"apiKey": SPOONACULAR_API_KEY}, timeout=10)
            
            if detail_response.status_code == 200:
                detail_data = detail_response.json()
                detailed_recipes.append({
                    "id": recipe['id'],
                    "title": recipe['title'],
                    "ready_in_minutes": detail_data.get('readyInMinutes', 'N/A'),
                    "servings": detail_data.get('servings', 'N/A'),
                    "health_score": detail_data.get('healthScore', 0),
                    "used_ingredients": [i['name'] for i in recipe['usedIngredients']],
                    "missing_ingredients": [i['name'] for i in recipe['missedIngredients']],
                    "instructions": detail_data.get('instructions', 'Instructions not available')
                })
        
        return {
            "recipes": detailed_recipes,
            "total_found": len(recipes)
        }
    except:
        return {"error": "Recipe search failed"}

def analyze_nutrition(recipe_name: str) -> Dict:
    """Get nutrition analysis for a recipe by searching for it."""
    if not SPOONACULAR_API_KEY:
        return {"error": "API key not found"}
    
    # First search for the recipe
    search_url = "https://api.spoonacular.com/recipes/complexSearch"
    search_params = {
        "apiKey": SPOONACULAR_API_KEY,
        "query": recipe_name,
        "number": 1,
        "addRecipeInformation": True,
        "addRecipeNutrition": True
    }
    
    try:
        search_response = requests.get(search_url, params=search_params, timeout=15)
        search_response.raise_for_status()
        search_data = search_response.json()
        
        if not search_data.get('results'):
            return {"error": f"No recipe found for '{recipe_name}'"}
        
        recipe = search_data['results'][0]
        
        if 'nutrition' not in recipe:
            return {"error": "No nutrition data available for this recipe"}
        
        nutrients = {n['name']: n['amount'] for n in recipe['nutrition']['nutrients']}
        calories = round(nutrients.get('Calories', 0))
        protein = round(nutrients.get('Protein', 0), 1)
        carbs = round(nutrients.get('Carbohydrates', 0), 1)
        fat = round(nutrients.get('Fat', 0), 1)
        fiber = round(nutrients.get('Fiber', 0), 1)
        sodium = round(nutrients.get('Sodium', 0), 1)
        
        # Health insights
        health_insights = []
        if protein > 25:
            health_insights.append("✅ High protein - great for muscle building")
        if fiber > 5:
            health_insights.append("✅ High fiber - supports digestive health")
        if sodium < 600:
            health_insights.append("✅ Low sodium - heart-friendly")
        if calories < 400:
            health_insights.append("✅ Low calorie - good for weight management")
        
        return {
            "recipe_title": recipe.get('title', 'Recipe'),
            "servings": recipe.get('servings', 1),
            "ready_in_minutes": recipe.get('readyInMinutes', 'N/A'),
            "health_score": recipe.get('healthScore', 0),
            "calories": calories,
            "protein": protein,
            "carbs": carbs,
            "fat": fat,
            "fiber": fiber,
            "sodium": sodium,
            "health_insights": health_insights
        }
    except:
        return {"error": "Nutrition analysis failed"}


def estimate_costs(ingredients: List[str], servings: int = 4) -> Dict:
    """Detailed cost estimation with budget tips."""
    prices = {
        "chicken breast": 6.99, "ground beef": 5.99, "salmon": 12.99,
        "rice": 2.99, "pasta": 1.99, "broccoli": 2.99, "tomatoes": 3.99,
        "cheese": 5.99, "onion": 1.49, "garlic": 2.99, "olive oil": 7.99
    }
    
    cost_breakdown = []
    total_cost = 0
    
    for ingredient in ingredients:
        ingredient_lower = ingredient.lower().strip()
        cost = 3.99  # default
        
        for key, price in prices.items():
            if key in ingredient_lower or any(word in ingredient_lower for word in key.split()):
                cost = price
                break
        
        adjusted_cost = (cost * servings) / 4
        total_cost += adjusted_cost
        cost_breakdown.append({
            "name": ingredient.title(),
            "cost": round(adjusted_cost, 2)
        })
    
    # Budget tips
    budget_tips = []
    if total_cost > 30:
        budget_tips.append("💡 Consider buying in bulk for better prices")
    if total_cost > 40:
        budget_tips.append("💡 Look for seasonal alternatives to reduce costs")
    budget_tips.append("💡 Shop at local markets for fresher, cheaper produce")
    
    return {
        "total_cost": round(total_cost, 2),
        "cost_per_serving": round(total_cost / servings, 2),
        "servings": servings,
        "breakdown": cost_breakdown,
        "budget_tips": budget_tips
    }

def create_meal_plan(dietary_preference: str = "balanced", people: int = 2, days: int = 7, budget: str = "moderate", user=None, restrictions=None) -> Dict:
    """Create comprehensive weekly meal plan with nutrition and shopping list.
    If user and restrictions are provided, uses RAG to find Turkish recipes that comply with restrictions."""
    
    # Default meals (fallback if RAG is not available or user doesn't have restrictions)
    default_meals = {
        "breakfast": [
            {"name": "Overnight Oats with Berries", "calories": 320, "protein": 12, "cost": 2.50},
            {"name": "Veggie Scramble with Toast", "calories": 280, "protein": 18, "cost": 3.20},
            {"name": "Greek Yogurt Parfait", "calories": 250, "protein": 15, "cost": 2.80}
        ],
        "lunch": [
            {"name": "Quinoa Buddha Bowl", "calories": 420, "protein": 16, "cost": 4.50},
            {"name": "Chicken Caesar Wrap", "calories": 380, "protein": 25, "cost": 5.20},
            {"name": "Lentil Vegetable Soup", "calories": 340, "protein": 18, "cost": 3.80}
        ],
        "dinner": [
            {"name": "Grilled Salmon with Vegetables", "calories": 520, "protein": 35, "cost": 8.90},
            {"name": "Chicken Stir Fry with Brown Rice", "calories": 480, "protein": 32, "cost": 6.50},
            {"name": "Vegetable Curry with Quinoa", "calories": 450, "protein": 15, "cost": 5.20}
        ]
    }
    
    # OPTIMIZATION: RAG çok yavaş, varsayılan yemekleri kullan ve kısıtlamalara göre filtrele
    # Sadece kullanıcı özellikle Türk yemekleri isterse RAG kullan
    meals = default_meals.copy()
    
    # Kısıtlamalara göre varsayılan yemekleri filtrele (HIZLI)
    if restrictions:
        active_restrictions = [r.ingredient_name.lower().strip() for r in restrictions if r.is_active]
        if active_restrictions:
            for meal_type in meals:
                filtered_meals = []
                for meal in meals[meal_type]:
                    meal_name_lower = meal["name"].lower()
                    # Kısıtlı malzeme içeriyor mu kontrol et
                    contains_restricted = False
                    for restriction in active_restrictions:
                        if restriction in meal_name_lower:
                            contains_restricted = True
                            break
                    
                    if not contains_restricted:
                        filtered_meals.append(meal)
                
                # Eğer tüm yemekler filtrelendiyse, alternatif yemekler ekle
                if not filtered_meals:
                    # Kısıtlamalara uygun alternatif yemekler
                    alternatives = {
                        "breakfast": [
                            {"name": "Fruit Salad", "calories": 200, "protein": 2, "cost": 2.00},
                            {"name": "Avocado Toast", "calories": 300, "protein": 10, "cost": 3.50},
                            {"name": "Smoothie Bowl", "calories": 250, "protein": 8, "cost": 3.00}
                        ],
                        "lunch": [
                            {"name": "Vegetable Stir Fry", "calories": 350, "protein": 12, "cost": 4.00},
                            {"name": "Rice Bowl with Vegetables", "calories": 400, "protein": 15, "cost": 4.50},
                            {"name": "Pasta Primavera", "calories": 380, "protein": 14, "cost": 4.20}
                        ],
                        "dinner": [
                            {"name": "Grilled Vegetables", "calories": 300, "protein": 10, "cost": 5.00},
                            {"name": "Mushroom Risotto", "calories": 450, "protein": 12, "cost": 6.00},
                            {"name": "Vegetable Pasta", "calories": 420, "protein": 15, "cost": 5.50}
                        ]
                    }
                    # Alternatifleri de kontrol et
                    for alt_meal in alternatives.get(meal_type, []):
                        alt_name_lower = alt_meal["name"].lower()
                        contains_restricted = False
                        for restriction in active_restrictions:
                            if restriction in alt_name_lower:
                                contains_restricted = True
                                break
                        if not contains_restricted:
                            filtered_meals.append(alt_meal)
                    
                    # Hala boşsa, orijinal yemekleri kullan (en azından bir şey olsun)
                    if not filtered_meals:
                        meals[meal_type] = default_meals[meal_type]
                    else:
                        meals[meal_type] = filtered_meals[:3]
                else:
                    meals[meal_type] = filtered_meals
    
    budget_multipliers = {"low": 0.7, "moderate": 1.0, "high": 1.3}
    multiplier = budget_multipliers.get(budget.lower(), 1.0)
    
    weekly_plan = {}
    shopping_list = set()
    total_weekly_cost = 0
    total_weekly_calories = 0
    total_weekly_protein = 0
    
    day_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    
    for day in day_names[:days]:
        daily_meals = {}
        daily_calories = 0
        daily_protein = 0
        daily_cost = 0
        
        for meal_type in ["breakfast", "lunch", "dinner"]:
            selected_meal = random.choice(meals[meal_type])
            daily_meals[meal_type] = {
                "name": selected_meal["name"],
                "calories": selected_meal["calories"],
                "protein": selected_meal["protein"]
            }
            
            meal_cost = selected_meal["cost"] * people * multiplier
            daily_calories += selected_meal["calories"]
            daily_protein += selected_meal["protein"]
            daily_cost += meal_cost
            
            # Add to shopping list
            if "chicken" in selected_meal["name"].lower():
                shopping_list.add("Chicken breast")
            if "salmon" in selected_meal["name"].lower():
                shopping_list.add("Salmon fillets")
            if "vegetable" in selected_meal["name"].lower():
                shopping_list.update(["Mixed vegetables", "Onions", "Garlic"])
            if "quinoa" in selected_meal["name"].lower():
                shopping_list.add("Quinoa")
            if "oats" in selected_meal["name"].lower():
                shopping_list.add("Rolled oats")
        
        weekly_plan[day] = daily_meals
        total_weekly_cost += daily_cost
        total_weekly_calories += daily_calories
        total_weekly_protein += daily_protein
    
    # Generate insights
    avg_daily_calories = round(total_weekly_calories / days)
    avg_daily_protein = round(total_weekly_protein / days, 1)
    
    insights = []
    if avg_daily_calories < 1800:
        insights.append("⚠️ Consider adding healthy snacks to meet calorie needs")
    elif avg_daily_calories > 2200:
        insights.append("💡 Calorie-dense meals - great for active lifestyles")
    
    if avg_daily_protein > 80:
        insights.append("✅ Excellent protein intake for muscle maintenance")
    elif avg_daily_protein < 60:
        insights.append("💡 Consider adding more protein sources")
    
    return {
        "meal_plan": weekly_plan,
        "total_weekly_cost": round(total_weekly_cost, 2),
        "cost_per_person_per_day": round(total_weekly_cost / (people * days), 2),
        "avg_daily_calories": avg_daily_calories,
        "avg_daily_protein": avg_daily_protein,
        "dietary_preference": dietary_preference,
        "serves": people,
        "days": days,
        "shopping_list": sorted(list(shopping_list)),
        "insights": insights
    }

def _format_recipe_response_directly(recipes_list: list, rag_context: str, max_score: float, query: str) -> str:
    """
    Direkt formatlanmış yanıt oluşturur - GPT çağrısına gerek yok.
    Bu optimizasyon 4-8 saniye kazandırır.
    """
    if not recipes_list:
        return f"Üzgünüm, '{query}' için tarif bulamadım. Lütfen başka bir tarif deneyin veya tariflerin yüklendiğinden emin olun."
    
    # Mamma Mia! gibi karakteristik ifadeler ekle
    greeting = "Mamma Mia! " if max_score > 0.50 else ""
    
    formatted = f"{greeting}🔍 Türk mutfağından {len(recipes_list)} tarif buldum"
    if max_score > 0.35:
        formatted += f" (benzerlik: {max_score:.0%})"
    formatted += ":\n\n"
    
    formatted += rag_context
    formatted += "\n\n💡 Bu tariflerden birini denemek ister misin? Daha detaylı bilgi için söylemen yeterli!"
    
    return formatted


def search_turkish_recipes_rag(query: str, limit: int = 3, user=None, restrictions=None) -> dict:
    rag = TurkishRecipeRAG()
    # Filtreleme yapmadan tarifleri getiriyoruz
    similar = rag.search_similar_recipes(query, top_k=limit) 

    if not similar:
        return {
            "recipes": [], 
            "total_found": 0, 
            "rag_context": "", 
            "source": "turkish_rag",
            "max_score": 0.0,
            "high_confidence": False,
            "formatted_response": None
        }

    # --- DEĞİŞİKLİK BURADA ---
    # Eski kod burada "restrictions" varsa döngü kurup "violates" kontrolü yapıyordu.
    # O kısmı TAMAMEN SİLİYORUZ. 
    # Çünkü tarifi AI'ya göndermeliyiz ki AI içinden malzemeyi çıkarabilsin.
    
    # Güven skoru hesabı
    max_score = max([s['score'] for s in similar]) if similar else 0.0
    high_confidence = max_score > 0.35
    
    # Context oluştur
    rag_context = rag.get_rag_context(query, top_k=limit)
    recipes_list = [{"title": s['recipe'].title, "id": s['recipe'].id, "score": s['score']} for s in similar]
    
    # NOT: _format_recipe_response_directly fonksiyonunu burada kullanmıyoruz 
    # veya o fonksiyonu da kısıtlamaları dikkate alacak şekilde güncellemek gerekir.
    # Şimdilik AI'ya bırakmak en doğrusu olduğu için formatted_response'u boş geçiyoruz 
    # ki GPT devreye girip tarifi düzenlesin.
    
    return {
        "recipes": recipes_list,
        "total_found": len(similar),
        "rag_context": rag_context,
        "source": "turkish_rag",
        "max_score": max_score,
        "high_confidence": high_confidence,
        "formatted_response": None # Burayı None yaptık, GPT düzenlesin.
    }
    # function_handler.py dosyasının EN ALTINA ekle:

def execute_function_call(function_name: str, function_args: dict, user, restrictions) -> str:
    """
    Tüm fonksiyon çağrılarını tek bir merkezden yönetir.
    Views.py'deki kalabalığı buraya toplar ve RAG kısıtlamalarını zorlar.
    """
    response_data = None

    # 1. KISITLAMA YÖNETİMİ
    if function_name == "manage_restrictions":
        response_data = handle_manage_restrictions(
            action=function_args.get('action'), 
            ingredient=function_args.get('ingredient'), 
            user=user
        )

    # 2. KAYITLI İÇERİK YÖNETİMİ
    elif function_name == "manage_saved_content":
        response_data = handle_manage_saved_content(
            action=function_args.get('action'), 
            user=user,
            last_recipe_content=function_args.get('last_recipe_content')
        )

    # 3. KISITLAMA KONTROLÜ
    elif function_name == "check_restrictions":
        response_data = handle_check_restrictions(
            recipe_name=function_args.get('recipe_name'), 
            user=user,
            restrictions=restrictions,
            recipe_content=function_args.get('recipe_content')
        )
    
    elif function_name == "handle_restriction_choice":
        response_data = handle_restriction_choice(
            choice=function_args.get('choice'),
            ingredient=function_args.get('ingredient'),
            user=user,
            recipe_name=function_args.get('recipe_name')
        )

    # 4. TARİF VE ANALİZ (Spoonacular)
    elif function_name == "search_recipes":
        response_data = search_recipes(
            ingredients=function_args.get('ingredients'), 
            diet_type=function_args.get('diet_type')
        )
    elif function_name == "analyze_nutrition":
        response_data = analyze_nutrition(recipe_name=function_args.get('recipe_name'))
    elif function_name == "estimate_costs":
        response_data = estimate_costs(
            ingredients=function_args.get('ingredients'), 
            servings=function_args.get('servings', 4)
        )
    elif function_name == "create_meal_plan":
        response_data = create_meal_plan(
            dietary_preference=function_args.get('dietary_preference', "balanced"),
            people=function_args.get('people', 2),
            days=function_args.get('days', 7),
            budget=function_args.get('budget', "moderate"),
            user=user,
            restrictions=restrictions
        )

    # 5. TÜRK YEMEKLERİ (RAG) - KRİTİK NOKTA BURASI
    elif function_name == "search_turkish_recipes_rag":
        # RAG işlemini yap
        rag_response = search_turkish_recipes_rag(
            query=function_args.get("query"),
            limit=function_args.get("limit", 3),
            user=user,
            restrictions=restrictions
        )
        
        # --- KESİN KISITLAMA ENJEKSİYONU ---
        if isinstance(rag_response, dict):
            active_restrictions_list = [r.ingredient_name for r in restrictions if r.is_active]
            
            if active_restrictions_list:
                # Kısıtlama varsa "hazır cevabı" (formatted_response) SİL. 
                # Böylece GPT devreye girmek ZORUNDA kalır.
                rag_response['formatted_response'] = None
                
                original_rag_context = rag_response.get('rag_context', '')
                restrictions_str = ", ".join(active_restrictions_list).upper()
                query_name = function_args.get('query')
                
                # Context'i manipüle ediyoruz (AI bunu okuyacak)
                new_instruction = (
                    f"--- SİSTEM EMRİ: KISITLAMA UYGULA ---\n"
                    f"Kullanıcı '{query_name}' tarifi istedi.\n"
                    f"Kullanıcının şu YASAKLI MALZEMELERİ var: {restrictions_str}\n"
                    f"Veritabanından gelen aşağıdaki tarif bu malzemeleri İÇERİYOR.\n\n"
                    f"GÖREVİN:\n"
                    f"1. Tarifi kullanıcıya sunarken, YASAKLI MALZEMELERİ ÇIKAR veya DEĞİŞTİR.\n"
                    f"2. Tarifin adını 'Özel {query_name}' gibi güncelle.\n"
                    f"3. ASLA 'yasak var veremem' deme. Sadece tarifi uyarla.\n"
                    f"4. En alta 'Kısıtlamalarınız nedeniyle tarif uyarlandı' notunu ekle.\n\n"
                    f"--- VERİTABANINDAN GELEN HAM TARİF (BUNU DÜZENLE) ---\n"
                    f"{original_rag_context}"
                )
                
                rag_response['rag_context'] = new_instruction
            
        response_data = rag_response

    else:
        response_data = {"error": f"Bilinmeyen fonksiyon: {function_name}"}

    # JSON'a çevirip dönüyoruz
    if isinstance(response_data, dict):
        return json.dumps(response_data, ensure_ascii=False)
    return str(response_data)