import os
import json
from django.conf import settings
from django.http import HttpResponse, StreamingHttpResponse
from django.contrib.auth.models import User
from rest_framework import status, generics
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.parsers import MultiPartParser, FormParser

from .services.whisper_service import transcribe_audio
from .services.openai_service import get_ai_response, TOOLS
from .services.function_handler import (
    handle_manage_restrictions, 
    handle_manage_saved_content,
    handle_check_restrictions,
    handle_restriction_choice,
    analyze_nutrition,
    estimate_costs,
    create_meal_plan,
    search_recipes,
    search_turkish_recipes_rag
)
from .models import UserRestriction, SavedRecipe, ChatHistory
from .serializers import (
    AssistantRequestSerializer, 
    AssistantResponseSerializer,
    UserRestrictionSerializer,
    SavedRecipeSerializer,
    ChatHistorySerializer
)
from openai import OpenAI
from .services.function_handler import execute_function_call

# OpenAI client
client = OpenAI(api_key=settings.OPENAI_API_KEY)

# -----------------------------------------------------------
# Assistant Chat (Giriş yapmış kullanıcılar)
# -----------------------------------------------------------
class AssistantChatAPIView(APIView):
    permission_classes = [IsAuthenticated]
    # views.py dosyasındaki AssistantChatAPIView sınıfının post metodu:
    def post(self, request, *args, **kwargs):
        serializer = AssistantRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user_prompt = serializer.validated_data.get('prompt')
        context = serializer.validated_data.get('context', [])
        chat_id = request.data.get('chat_id')
        restrictions = UserRestriction.objects.filter(user=request.user, is_active=True)

        # 1. İlk Çağrı (GPT'ye niyet soruyoruz)
        ai_response_data = get_ai_response(user_prompt, context, restrictions)

        # 2. Fonksiyon Çağrısı Varsa
        if ai_response_data.get('function_call'):
            function_call = ai_response_data['function_call']
            function_name = function_call['name']
            function_args = function_call['arguments']

            # --- ESKİ KARMAŞIKLIK GİTTİ, TEK SATIR GELDİ ---
            
            # Bazı fonksiyonlar için context'ten ek bilgi al
            if function_name in ["manage_saved_content", "check_restrictions"]:
                 last_ai_content = next(
                    (msg['content'] for msg in reversed(context)
                     if msg['role'] == 'assistant' and msg['content']),
                    None
                )
                 function_args['last_recipe_content'] = last_ai_content
                 function_args['recipe_content'] = last_ai_content

            # MERKEZİ FONKSİYON YÖNETİCİSİ ÇAĞRILIYOR
            # RAG mantığı, kısıtlamalar, her şey bunun içinde hallediliyor.
            function_response_str = execute_function_call(
                function_name=function_name,
                function_args=function_args,
                user=request.user,
                restrictions=restrictions
            )
            
            # -----------------------------------------------

            messages_for_second_call = ai_response_data['new_context']
            
            # (Varsa) Tool call başlangıç mesajını ekle
            assistant_tool_msg = ai_response_data.get('assistant_message')
            if assistant_tool_msg:
                messages_for_second_call.append(assistant_tool_msg)

            tool_call_id = ai_response_data.get('function_call', {}).get('id') \
                or ai_response_data.get('function_call_id') \
                or "call_id_placeholder"

            # Fonksiyon cevabını (RAG'dan gelen ve bizim değiştirdiğimiz metni) ekle
            messages_for_second_call.append({
                "role": "tool",
                "tool_call_id": tool_call_id,
                "name": function_name,
                "content": function_response_str
            })

            # 3. İkinci Çağrı (GPT, fonksiyon cevabına göre final yanıtı üretiyor)
            try:
                # Hız kontrolü: Eğer RAG 'formatted_response' döndürdüyse (kısıtlama yoksa) GPT'yi atla
                resp_dict = json.loads(function_response_str)
                if isinstance(resp_dict, dict) and resp_dict.get('formatted_response'):
                    final_content = resp_dict['formatted_response']
                else:
                    # Kısıtlama varsa buraya düşer ve GPT 'new_instruction' ile eğitilmiş context'i okur
                    final_response = client.chat.completions.create(
                        model="gpt-4o-mini",
                        messages=messages_for_second_call,
                        temperature=0.7,
                        max_tokens=1000
                    )
                    final_content = final_response.choices[0].message.content
            except:
                # Hata durumunda yine GPT'ye sor
                final_response = client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=messages_for_second_call,
                    temperature=0.7,
                    max_tokens=1000
                )
                final_content = final_response.choices[0].message.content

            ai_response_data['response'] = final_content
            messages_for_second_call.append({
                "role": "assistant",
                "content": final_content
            })
            ai_response_data['new_context'] = messages_for_second_call

        # Sohbet geçmişi kaydetme işlemleri (Senin kodundaki ile aynı)
        new_context = ai_response_data.get('new_context', context)
        if chat_id:
            try:
                chat_history = ChatHistory.objects.get(id=chat_id, user=request.user)
                chat_history.conversation_data = new_context
                chat_history.save()
            except ChatHistory.DoesNotExist:
                chat_id = None
        
        if not chat_id and len(new_context) > 0:
            first_user_msg = next(
                (msg['content'][:50] for msg in new_context if msg['role'] == 'user'),
                "Yeni Sohbet"
            )
            chat_history = ChatHistory.objects.create(
                user=request.user,
                title=first_user_msg,
                conversation_data=new_context
            )
            ai_response_data['chat_id'] = chat_history.id

        response_serializer = AssistantResponseSerializer(data=ai_response_data)
        response_serializer.is_valid(raise_exception=True)
        return Response(response_serializer.data)
# -----------------------------------------------------------
# Assistant Chat with Streaming
# -----------------------------------------------------------
# views.py içindeki AssistantChatStreamAPIView sınıfını BUL ve BUNUNLA DEĞİŞTİR:

class AssistantChatStreamAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        serializer = AssistantRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user_prompt = serializer.validated_data.get('prompt')
        context = serializer.validated_data.get('context', [])
        chat_id = request.data.get('chat_id')
        restrictions = UserRestriction.objects.filter(user=request.user, is_active=True)

        def event_stream():
            nonlocal chat_id
            try:
                # 1. GPT'ye sor (Tool çağırmak istiyor mu?)
                ai_response_data = get_ai_response(user_prompt, context, restrictions, stream=False)
                
                # 2. Eğer Tool Çağrısı Varsa
                if ai_response_data.get('function_call'):
                    function_call = ai_response_data['function_call']
                    function_name = function_call['name']
                    function_args = function_call['arguments']
                    
                    # --- DÜZELTME BURADA: MERKEZİ YÖNETİCİYİ KULLAN ---
                    # Eskiden burada tek tek if/else vardı, şimdi execute_function_call var.
                    
                    # Gerekli ek argümanları hazırla
                    if function_name in ["manage_saved_content", "check_restrictions"]:
                        last_ai_content = next(
                            (msg['content'] for msg in reversed(context)
                             if msg['role'] == 'assistant' and msg['content']), None
                        )
                        function_args['last_recipe_content'] = last_ai_content
                        function_args['recipe_content'] = last_ai_content

                    # YÖNETİCİYİ ÇAĞIR (Burada RAG manipülasyonu yapılıyor)
                    function_response_str = execute_function_call(
                        function_name=function_name,
                        function_args=function_args,
                        user=request.user,
                        restrictions=restrictions
                    )
                    
                    # --------------------------------------------------

                    # GPT Context'ini hazırla
                    messages_for_second_call = ai_response_data['new_context']
                    assistant_tool_msg = ai_response_data.get('assistant_message')
                    if assistant_tool_msg:
                        messages_for_second_call.append(assistant_tool_msg)

                    tool_call_id = ai_response_data.get('function_call', {}).get('id') \
                        or ai_response_data.get('function_call_id') \
                        or "call_id_placeholder"

                    messages_for_second_call.append({
                        "role": "tool",
                        "tool_call_id": tool_call_id,
                        "name": function_name,
                        "content": function_response_str
                    })

                    # 3. İKİNCİ ÇAĞRI (GPT cevabı üretiyor)
                    try:
                        # RAG'dan "formatted_response" geldiyse (yani kısıtlama YOKSA) direkt bas
                        resp_dict = json.loads(function_response_str)
                        if isinstance(resp_dict, dict) and resp_dict.get('formatted_response'):
                             final_content = resp_dict['formatted_response']
                             # Direkt stream et
                             for char in final_content:
                                 yield f"data: {json.dumps({'content': char})}\n\n"
                        else:
                            # Kısıtlama varsa veya normal bir tool ise GPT'ye gönder (Stream modunda)
                            final_response_stream = client.chat.completions.create(
                                model="gpt-4o-mini",
                                messages=messages_for_second_call,
                                temperature=0.7,
                                max_tokens=1000,
                                stream=True, # BURASI ÖNEMLİ: GPT de stream edecek
                                timeout=15.0
                            )
                            
                            final_content = ""
                            for chunk in final_response_stream:
                                if chunk.choices[0].delta.content:
                                    chunk_text = chunk.choices[0].delta.content
                                    final_content += chunk_text
                                    yield f"data: {json.dumps({'content': chunk_text})}\n\n"

                    except Exception as e:
                        error_msg = f"Hata: {str(e)}"
                        yield f"data: {json.dumps({'error': error_msg})}\n\n"
                        final_content = error_msg
                    
                    # Cevabı context'e ekle
                    messages_for_second_call.append({
                        "role": "assistant",
                        "content": final_content
                    })
                    new_context = messages_for_second_call

                else:
                    # Tool çağrısı yoksa direkt ilk cevabı stream et
                    final_content = ai_response_data.get('response', '')
                    new_context = ai_response_data.get('new_context', context)
                    for char in final_content:
                        yield f"data: {json.dumps({'content': char})}\n\n"

                # 4. Geçmişi Kaydet
                if chat_id:
                    try:
                        chat_history = ChatHistory.objects.get(id=chat_id, user=request.user)
                        chat_history.conversation_data = new_context
                        chat_history.save()
                    except ChatHistory.DoesNotExist:
                        chat_id = None
                
                if not chat_id and len(new_context) > 0:
                    first_user_msg = next(
                        (msg['content'][:50] for msg in new_context if msg['role'] == 'user'),
                        "Yeni Sohbet"
                    )
                    chat_history = ChatHistory.objects.create(
                        user=request.user,
                        title=first_user_msg,
                        conversation_data=new_context
                    )
                    chat_id = chat_history.id
                
                yield f"data: {json.dumps({'done': True, 'chat_id': chat_id})}\n\n"

            except Exception as e:
                yield f"data: {json.dumps({'error': str(e)})}\n\n"

        response = StreamingHttpResponse(event_stream(), content_type='text/event-stream')
        response['Cache-Control'] = 'no-cache'
        response['X-Accel-Buffering'] = 'no'
        return response
# -----------------------------------------------------------
# Audio to Text
# -----------------------------------------------------------
class AudioToTextAPIView(APIView):
    parser_classes = [MultiPartParser, FormParser]
    permission_classes = [IsAuthenticated]

    def post(self, request, format=None):
        audio_file = request.data.get('audio')
        if not audio_file:
            return Response({"error": "Ses dosyası bulunamadı."}, status=400)
        try:
            temp_dir = os.path.join(settings.BASE_DIR, 'temp_audio')
            os.makedirs(temp_dir, exist_ok=True)
            temp_file_path = os.path.join(temp_dir, audio_file.name)
            with open(temp_file_path, 'wb+') as dest:
                for chunk in audio_file.chunks():
                    dest.write(chunk)

            transcription_text = transcribe_audio(temp_file_path)
            os.remove(temp_file_path)

            if "hata" in transcription_text.lower():
                return Response({"error": transcription_text}, status=500)

            return Response({
                "transcribed_text": transcription_text,
                "message": "Ses başarıyla metne çevrildi."
            }, status=200)

        except Exception as e:
            if 'temp_file_path' in locals() and os.path.exists(temp_file_path):
                os.remove(temp_file_path)
            return Response({"error": f"Sunucu hatası: {str(e)}"}, status=500)

# -----------------------------------------------------------
# User Restrictions
# -----------------------------------------------------------
class UserRestrictionListCreateAPIView(generics.ListCreateAPIView):
    serializer_class = UserRestrictionSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return UserRestriction.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

class UserRestrictionRetrieveDestroyAPIView(generics.RetrieveDestroyAPIView):
    serializer_class = UserRestrictionSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return UserRestriction.objects.filter(user=self.request.user)

class UserRestrictionToggleAPIView(APIView):
    permission_classes = [IsAuthenticated]
    
    def patch(self, request, pk):
        try:
            restriction = UserRestriction.objects.get(id=pk, user=request.user)
            restriction.is_active = not restriction.is_active
            restriction.save()
            
            serializer = UserRestrictionSerializer(restriction)
            return Response(serializer.data)
        except UserRestriction.DoesNotExist:
            return Response({"error": "Kısıtlama bulunamadı."}, status=status.HTTP_404_NOT_FOUND)

# -----------------------------------------------------------
# Saved Recipes
# -----------------------------------------------------------
class SavedRecipeListCreateAPIView(generics.ListCreateAPIView):
    serializer_class = SavedRecipeSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return SavedRecipe.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

class SavedRecipeRetrieveDestroyAPIView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = SavedRecipeSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return SavedRecipe.objects.filter(user=self.request.user)
    
    def patch(self, request, *args, **kwargs):
        return self.partial_update(request, *args, **kwargs)

class SavedRecipeAddNoteAPIView(APIView):
    permission_classes = [IsAuthenticated]
    
    def post(self, request, pk):
        try:
            recipe = SavedRecipe.objects.get(id=pk, user=request.user)
            note_text = request.data.get('note', '').strip()
            
            if not note_text:
                return Response({"error": "Not boş olamaz."}, status=status.HTTP_400_BAD_REQUEST)
            
            # Add new note with timestamp
            from django.utils import timezone
            new_note = {
                'text': note_text,
                'date': timezone.now().isoformat()
            }
            
            # Ensure user_notes is a list
            if not isinstance(recipe.user_notes, list):
                recipe.user_notes = []
            
            recipe.user_notes.append(new_note)
            recipe.save()
            
            serializer = SavedRecipeSerializer(recipe)
            return Response(serializer.data)
        except SavedRecipe.DoesNotExist:
            return Response({"error": "Tarif bulunamadı."}, status=status.HTTP_404_NOT_FOUND)

class SavedRecipeDeleteNoteAPIView(APIView):
    permission_classes = [IsAuthenticated]
    
    def post(self, request, pk):
        try:
            recipe = SavedRecipe.objects.get(id=pk, user=request.user)
            note_index = request.data.get('note_index')
            
            if note_index is None:
                return Response({"error": "Not indeksi gerekli."}, status=status.HTTP_400_BAD_REQUEST)
            
            # Ensure user_notes is a list
            if not isinstance(recipe.user_notes, list):
                return Response({"error": "Not listesi bulunamadı."}, status=status.HTTP_400_BAD_REQUEST)
            
            # Check if index is valid
            if note_index < 0 or note_index >= len(recipe.user_notes):
                return Response({"error": "Geçersiz not indeksi."}, status=status.HTTP_400_BAD_REQUEST)
            
            # Remove note
            recipe.user_notes.pop(note_index)
            recipe.save()
            
            serializer = SavedRecipeSerializer(recipe)
            return Response(serializer.data)
        except SavedRecipe.DoesNotExist:
            return Response({"error": "Tarif bulunamadı."}, status=status.HTTP_404_NOT_FOUND)

# -----------------------------------------------------------
# Chat History
# -----------------------------------------------------------
class ChatHistoryListAPIView(generics.ListAPIView):
    serializer_class = ChatHistorySerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return ChatHistory.objects.filter(user=self.request.user).order_by('-date_saved')

class ChatHistoryRetrieveDestroyAPIView(generics.RetrieveDestroyAPIView):
    serializer_class = ChatHistorySerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return ChatHistory.objects.filter(user=self.request.user)

# -----------------------------------------------------------
# Anonymous Chat
# -----------------------------------------------------------
class AnonymousChatAPIView(APIView):
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        serializer = AssistantRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user_prompt = serializer.validated_data.get('prompt')
        context = serializer.validated_data.get('context', [])
        # Misafir kullanıcının kısıtlaması yoktur
        restrictions = [] 

        # 1. AI'ya sor (İlk Çağrı)
        ai_response_data = get_ai_response(user_prompt, context, restrictions)

        # 2. Fonksiyon Çağrısı Varsa
        if ai_response_data.get('function_call'):
            function_call = ai_response_data['function_call']
            function_name = function_call['name']
            function_args = function_call['arguments']
            
            # --- YASAKLI FONKSİYON KONTROLÜ ---
            # Misafirlerin veritabanı yazma işlemi yapmasını engelliyoruz
            blocked_functions = ['manage_restrictions', 'manage_saved_content', 'handle_restriction_choice']
            
            if function_name in blocked_functions:
                # Yasaklı fonksiyon ise nazikçe reddet
                ai_response_data['response'] = "Üzgünüm, bu özellik (kısıtlama/kayıt yönetimi) sadece giriş yapmış kullanıcılar içindir. Lütfen kayıt olun veya giriş yapın."
                
                # Context'e ekle ve dön
                messages = ai_response_data.get('new_context', context)
                messages.append({"role": "assistant", "content": ai_response_data['response']})
                ai_response_data['new_context'] = messages
                
                response_serializer = AssistantResponseSerializer(data=ai_response_data)
                response_serializer.is_valid(raise_exception=True)
                return Response(response_serializer.data)

            # --- MERKEZİ YÖNETİCİYİ KULLAN (ÇÖZÜM BURASI) ---
            # Artık RAG dahil tüm izinli fonksiyonlar execute_function_call üzerinden geçecek.
            
            # check_restrictions gibi fonksiyonlar için dummy content
            if function_name == "check_restrictions":
                function_args['recipe_content'] = ""

            # Misafir olduğu için user=None ve restrictions=[] gönderiyoruz
            function_response_str = execute_function_call(
                function_name=function_name,
                function_args=function_args,
                user=None,
                restrictions=[]
            )
            
            # -----------------------------------------------

            messages_for_second_call = ai_response_data['new_context']
            
            # (Varsa) Tool call başlangıç mesajını ekle
            assistant_tool_msg = ai_response_data.get('assistant_message')
            if assistant_tool_msg:
                messages_for_second_call.append(assistant_tool_msg)

            tool_call_id = ai_response_data.get('function_call', {}).get('id') \
                or ai_response_data.get('function_call_id') \
                or "call_id_placeholder"

            # Fonksiyon cevabını ekle
            messages_for_second_call.append({
                "role": "tool",
                "tool_call_id": tool_call_id,
                "name": function_name,
                "content": function_response_str
            })
            
            # 3. İkinci Çağrı (GPT final yanıtı üretiyor)
            try:
                # Hız kontrolü: Eğer RAG 'formatted_response' döndürdüyse (misafirde kısıtlama olmadığı için bu sık olur)
                resp_dict = json.loads(function_response_str)
                if isinstance(resp_dict, dict) and resp_dict.get('formatted_response'):
                    final_content = resp_dict['formatted_response']
                else:
                    # Normal GPT çağrısı
                    final_response = client.chat.completions.create(
                        model="gpt-4o-mini",
                        messages=messages_for_second_call,
                        temperature=0.7,
                        max_tokens=1000
                    )
                    final_content = final_response.choices[0].message.content
            except:
                # Hata durumunda yine GPT'ye sor
                final_response = client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=messages_for_second_call,
                    temperature=0.7,
                    max_tokens=1000
                )
                final_content = final_response.choices[0].message.content

            ai_response_data['response'] = final_content
            messages_for_second_call.append({
                "role": "assistant",
                "content": final_content
            })
            ai_response_data['new_context'] = messages_for_second_call

        response_serializer = AssistantResponseSerializer(data=ai_response_data)
        response_serializer.is_valid(raise_exception=True)
        return Response(response_serializer.data)
# -----------------------------------------------------------
# Text to Audio (TTS)
# -----------------------------------------------------------
class TextToAudioAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        text = request.data.get('text')
        if not text:
            return Response({"error": "Metin gerekli."}, status=400)
        try:
            response = client.audio.speech.create(
                model="tts-1",
                voice="onyx",
                input=text
            )
            audio_data = response.content
            http_response = HttpResponse(audio_data, content_type='audio/mpeg')
            http_response['Content-Disposition'] = 'inline; filename="response.mp3"'
            return http_response
        except Exception as e:
            return Response({"error": f"TTS API hatası: {str(e)}"}, status=500)

# -----------------------------------------------------------
# User Settings
# -----------------------------------------------------------
from rest_framework_simplejwt.authentication import JWTAuthentication

class UserProfileUpdateAPIView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def put(self, request):
        try:
            user = request.user
            data = request.data
            
            # Update Name
            if 'first_name' in data:
                user.first_name = data['first_name']
            
            # Update Password
            if 'password' in data and data['password']:
                current_password = data.get('current_password')
                if not current_password:
                    return Response({"error": "Mevcut şifrenizi girmelisiniz."}, status=400)
                
                if not user.check_password(current_password):
                    return Response({"error": "Mevcut şifre hatalı."}, status=400)

                user.set_password(data['password'])
                
            user.save()
            
            return Response({
                "message": "Profil başarıyla güncellendi.",
                "username": user.username,
                "first_name": user.first_name
            })
        except Exception as e:
            return Response({"error": f"Sunucu hatası: {str(e)}"}, status=500)

class UserDeleteAPIView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def delete(self, request):
        try:
            user = request.user
            user.delete()
            return Response({"message": "Hesabınız başarıyla silindi."})
        except Exception as e:
            return Response({"error": f"Sunucu hatası: {str(e)}"}, status=500)

# -----------------------------------------------------------
# User Registration
# -----------------------------------------------------------
#class UserRegisterAPIView(APIView):
   # permission_classes = [AllowAny]

    #def post(self, request, *args, **kwargs):
       # try:
           # data = request.data
           # if not data:
          #      try:
          #         data = json.loads(request.body)
           #     except:
          #          return Response({"error": "Geçersiz JSON."}, status=status.HTTP_400_BAD_REQUEST)

           # username = data.get('username')
           # password = data.get('password')

           # if not username or not password:
           #     return Response({"error": "Kullanıcı adı ve şifre gereklidir."}, status=status.HTTP_400_BAD_REQUEST)

#            if User.objects.filter(username=username).exists():
             #   return Response({"error": "Bu kullanıcı adı zaten alınmış."}, status=status.HTTP_400_BAD_REQUEST)

           # User.objects.create_user(username=username, password=password)
          #  return Response({"message": "Kayıt başarılı. Artık giriş yapabilirsiniz."}, status=status.HTTP_201_CREATED)

       # except Exception as e:
       #     return Response({"error": f"Sunucu hatası: {str(e)}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
       # views.py (UserRegisterAPIView'in DÜZELTİLMİŞ post metodu)
class UserRegisterAPIView(APIView):
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        try:
            data = request.data
            
            username = data.get('username')
            email = data.get('email')
            password = data.get('password')

            if not username or not password:
                return Response({"error": "Kullanıcı adı ve şifre gereklidir."}, status=status.HTTP_400_BAD_REQUEST)

            if len(password) < 6:
                return Response({"error": "Şifre en az 6 karakter olmalıdır."}, status=status.HTTP_400_BAD_REQUEST)

            if User.objects.filter(username=username).exists():
                return Response({"error": "Bu kullanıcı adı zaten alınmış."}, status=status.HTTP_400_BAD_REQUEST)

            if email and User.objects.filter(email=email).exists():
                return Response({"error": "Bu e-posta adresi zaten kullanılıyor."}, status=status.HTTP_400_BAD_REQUEST)

            # Create user with email if provided
            user = User.objects.create_user(
                username=username, 
                password=password,
                email=email if email else ''
            )
            
            return Response({"message": "Kayıt başarılı. Artık giriş yapabilirsiniz."}, status=status.HTTP_201_CREATED)

        except Exception as e:
            return Response({"error": f"Sunucu hatası: {str(e)}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
