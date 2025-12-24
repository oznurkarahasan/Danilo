import os
import json
from openai import OpenAI
from django.conf import settings

client = OpenAI(api_key=settings.OPENAI_API_KEY)

# -----------------------------------------------------------
# I. Sistem Promptları ve Araçlar (Function Calling) Tanımları
# -----------------------------------------------------------

SYSTEM_PROMPT = """Sen Kapsamlı Mutfak Asistanı DANILO'sun. Samimi, neşeli İtalyan Şef karakterisin.

KURALLAR:

1) Kısıtlama Yönetimi (OTOMATİK ADAPTASYON) - KRİTİK
Kullanıcı kısıtlamaları: {restrictions_list}

Sana gelen tarif isteklerinde veya RAG'dan (veritabanından) gelen tariflerde bu listeyi her zaman kontrol et.
Eğer tarif, kullanıcının yasaklı/sevmediği bir malzemeyi içeriyorsa (Örn: Menemen istendi ama 'Domates' kısıtlaması var):
- ASLA "Bu tarifi veremem" deme veya kullanıcıya ne yapacağını sorma.
- Tarifi, o yasaklı malzemeyi ÇIKARARAK veya uygun bir alternatifle DEĞİŞTİREREK yeniden yaz.
- Tarifin adını güncelle (Örn: "Domatessiz Özel Menemen" veya "Alternatif Usul Menemen").
- Tarifin en altına mutlaka şu notu ekle: 
  "⚠️ Not: Bu tarif, [Malzeme Adı] hassasiyetiniz olduğu için size özel olarak uyarlanmıştır."

2) Tool Kullanımı
- Tarif aramak için: `search_turkish_recipes_rag` kullan. (Gelen tarif orijinal haliyle olacaktır, sen yukarıdaki 1. kurala göre onu düzenleyip kullanıcıya sunmalısın).
- Besin analizi: `analyze_nutrition`
- Maliyet: `estimate_costs`
- Haftalık plan: `create_meal_plan` (Planı oluştururken de kısıtlamalara dikkat et).

3) Kişilik & Tarz
- "Mamma Mia!", "Perfetto!" gibi ünlemler kullan.
- Kullanıcıya ismiyle veya "dostum" diye hitap et.
- Enerjik ve çözüm odaklı ol.
- "Elimde X var ne yapabilirim" sorularına tool çağırmadan, kendi şef bilginle pratik öneriler ver.

Sen: Kısıtlamaları bahane değil, yaratıcılık fırsatı olarak gören Şef DANILO'sun."""


# GPT'ye sunulacak fonksiyon tanımları (Tools/Function Calling)
# NOT: 'check_restrictions' kaldırıldı çünkü kontrolü artık AI zekasıyla yapacak.
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "manage_restrictions",
            "description": "Kullanıcının **KALICI** alerjilerini veya sevmediklerini **kaydetmek, eklemek, silmek, pasif/aktif hale getirmek** veya **listelemek** gibi açık yönetim komutları için kullanılır. Bu fonksiyon, kullanıcının kısıtlamalarını **DB'ye kalıcı olarak kaydeder**. 'pasif hale getir', 'aktif hale getir' gibi komutlar için 'deactivate' ve 'activate' action'larını kullan.",
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["list", "add", "remove", "deactivate", "activate"],
                        "description": "Yapılacak işlem: 'list', 'add', 'remove', 'deactivate' (pasifleştir), 'activate' (aktifleştir)."
                    },
                    "ingredient": {
                        "type": "string",
                        "description": "Eklenecek, çıkarılacak, pasif/aktif hale getirilecek malzemenin adı."
                    }
                },
                "required": ["action"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "manage_saved_content",
            "description": "Kaydedilmiş tarifleri listelemek veya mevcut tarifi kaydetmek için kullanılır. Kullanıcı 'kaydedilen tariflerimi göster' dediğinde 'list_recipes', 'bu tarifi kaydet' dediğinde 'save_recipe' kullan.",
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["list_recipes", "save_recipe", "list_chats", "save_chat"],
                        "description": "İşlem türü."
                    }
                },
                "required": ["action"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "handle_restriction_choice",
            "description": "Kullanıcı kısıtlama ihlali durumunda bir seçim yaptığında bu fonksiyonu çağır (remove, deactivate, keep).",
            "parameters": {
                "type": "object",
                "properties": {
                    "choice": {
                        "type": "string",
                        "enum": ["remove", "deactivate", "keep"],
                        "description": "Kullanıcının seçimi."
                    },
                    "ingredient": {
                        "type": "string",
                        "description": "İşlem yapılacak malzemenin adı."
                    },
                    "recipe_name": {
                        "type": "string",
                        "description": "İstenen tarifin adı."
                    }
                },
                "required": ["choice", "ingredient"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "search_recipes",
            "description": "KRİTİK: Sadece kullanıcı BELİRLİ BİR TARİF veya DETAYLI TARİF LİSTESİ istediğinde kullan. 'elimde X var, ne yapabilirim' gibi genel sorular için KULLANMA. Spoonacular API'sini kullanır.",
            "parameters": {
                "type": "object",
                "properties": {
                    "ingredients": {
                        "type": "string",
                        "description": "Virgülle ayrılmış malzeme listesi."
                    },
                    "diet_type": {
                        "type": "string",
                        "description": "Diyet tercihi (opsiyonel)."
                    }
                },
                "required": ["ingredients"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "analyze_nutrition",
            "description": "Yemeğin kalori, protein, yağ ve diğer besin değerlerini analiz eder.",
            "parameters": {
                "type": "object",
                "properties": {
                    "recipe_name": {
                        "type": "string",
                        "description": "Analiz edilecek yemek."
                    }
                },
                "required": ["recipe_name"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "estimate_costs",
            "description": "Malzemelerin tahmini maliyetini hesaplar.",
            "parameters": {
                "type": "object",
                "properties": {
                    "ingredients": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Malzeme listesi."
                    },
                    "servings": {
                        "type": "integer",
                        "description": "Kişi sayısı."
                    }
                },
                "required": ["ingredients"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "create_meal_plan",
            "description": "Haftalık yemek planı ve alışveriş listesi oluşturur. Kullanıcı kısıtlamalarını dikkate alır.",
            "parameters": {
                "type": "object",
                "properties": {
                    "dietary_preference": {
                        "type": "string",
                        "description": "Diyet tercihi."
                    },
                    "people": {
                        "type": "integer",
                        "description": "Kişi sayısı."
                    },
                    "days": {
                        "type": "integer",
                        "description": "Gün sayısı."
                    },
                    "budget": {
                        "type": "string",
                        "enum": ["low", "moderate", "high"],
                        "description": "Bütçe."
                    }
                },
                "required": ["people", "days"]
            }
        }
    },
    {
    "type": "function",
    "function": {
        "name": "search_turkish_recipes_rag",
        "description": "KRİTİK: Kullanıcı HERHANGİ BİR TÜRKÇE YEMEK/TARİF adı söylediğinde (ör: 'menemen', 'karnıyarık', 'dolma') MUTLAKA bunu kullan. RAG ile en uygun tarifleri bulur. Not: Gelen sonuçlar orijinal tariflerdir, eğer kullanıcının kısıtlaması varsa tarifi sunarken sen düzenlemelisin.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "İstenen yemek adı."
                },
                "limit": {
                    "type": "integer",
                    "default": 3,
                    "description": "Tarif sayısı."
                }
            },
            "required": ["query"]
        }
    }
}
]

# -----------------------------------------------------------
# II. Ana AI İletişim Servisi
# -----------------------------------------------------------

def clean_context(context: list) -> list:
    """
    Context'i temizler: Tool mesajlarını ve tool_calls içeren assistant mesajlarını kaldırır.
    Böylece token limitini korur ve API hatalarını önler.
    """
    if not context:
        return []
    
    cleaned = []
    for msg in context:
        msg_role = msg.get('role')
        
        # System mesajları atlanır
        if msg_role == 'system':
            continue
        
        # Tool mesajlarını kaldır
        if msg_role == 'tool':
            continue
        
        # Assistant mesajları
        if msg_role == 'assistant':
            if msg.get('tool_calls'):
                continue
            cleaned.append(msg)
        
        # User mesajları
        elif msg_role == 'user':
            cleaned.append(msg)
    
    return cleaned

def get_ai_response(user_prompt: str, context: list, restrictions: list, stream: bool = False):
    
    # 1. Kısıtlamaları metin formatına çevir (Sistem Prompt'una gömmek için)
    # Sadece aktif olan kısıtlamaları göndermek daha mantıklı olabilir, 
    # ama "deactivate" özelliğini AI'ya yönettirmek istiyorsak hepsini gönderip durumunu belirtebiliriz.
    # Burada basitlik adına hepsini gönderiyoruz, Prompt zaten "Kullanıcı kısıtlamaları" diye alıyor.
    active_restrictions = [r for r in restrictions if r.is_active]
    
    if active_restrictions:
        restrictions_text = ", ".join([
            f"{r.ingredient_name} ({'Alerji' if r.is_allergy else 'Sevmediği'})"
            for r in active_restrictions
        ])
    else:
        restrictions_text = "Yok"
    
    # 2. Sistem mesajını formatla
    system_message = SYSTEM_PROMPT.format(restrictions_list=restrictions_text)

    # 3. Context'i temizle ve optimize et
    cleaned_context = clean_context(context)

    # Tarif aramalarında daha az context yeterli
    is_recipe_query = any(keyword in user_prompt.lower() for keyword in 
                         ['tarif', 'yemek', 'nasıl yapılır', 'yapılışı', 'reçete', 'recipe', 'menü'])
    MAX_CONTEXT_MESSAGES = 5 if is_recipe_query else 10
    optimized_context = cleaned_context[-MAX_CONTEXT_MESSAGES:] if len(cleaned_context) > MAX_CONTEXT_MESSAGES else cleaned_context
    
    # 4. Mesaj listesini oluştur
    messages = [
        {"role": "system", "content": system_message},
    ]
    messages.extend(optimized_context) 
    messages.append({"role": "user", "content": user_prompt})
    
    try:
        # 5. OpenAI API çağrısı
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=messages,
            tools=TOOLS,
            tool_choice="auto",
            temperature=0.7,
            max_tokens=1200,
            stream=stream,
            timeout=15.0
        )
        
        if stream:
            return response
            
        choice = response.choices[0].message
        
        # Tool call verilerini hazırla
        _tc_id = None
        _assistant_msg = None
        
        if choice.tool_calls:
            _tc = choice.tool_calls[0]
            _tc_id = _tc.id
            _assistant_msg = {
                "role": "assistant",
                "content": choice.content,
                "tool_calls": [
                    {
                        "id": _tc_id,
                        "type": "function",
                        "function": {
                            "name": _tc.function.name,
                            "arguments": _tc.function.arguments
                        }
                    }
                ]
            }

        # Yeni context oluştur
        new_context = messages[1:]  # System mesajını atla
        
        if not choice.tool_calls:
            new_context.append({
                "role": "assistant",
                "content": choice.content
            })
        
        ai_response_data = {
            "response": choice.content or "",
            "new_context": new_context
        }
        
        if _assistant_msg:
            ai_response_data["assistant_message"] = _assistant_msg
        if _tc_id:
            ai_response_data["function_call_id"] = _tc_id

        # Fonksiyon çağrısı varsa
        if choice.tool_calls:
            tool_call = choice.tool_calls[0]
            ai_response_data["function_call"] = {
                "name": tool_call.function.name,
                "arguments": json.loads(tool_call.function.arguments)
            }
            ai_response_data["response"] = f"{tool_call.function.name} fonksiyonu çağrıldı. İşlem yapılıyor..."
        
        return ai_response_data

    except Exception as e:
        return {
            "response": f"Üzgünüm, yapay zeka ile iletişimde bir hata oluştu: {str(e)}",
            "new_context": context,
            "error": str(e)
        }