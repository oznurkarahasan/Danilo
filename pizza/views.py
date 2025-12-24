from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.conf import settings
from openai import OpenAI

client = OpenAI(api_key=settings.OPENAI_API_KEY)


class PizzaModeAPIView(APIView):
    authentication_classes = []
    permission_classes = []

    def post(self, request):
        user_message = request.data.get("message", "").lower()

        # 1) Malzemeler alınmamışsa
        if "malzemeler" not in request.session:
            request.session["malzemeler"] = user_message

        # 2) Artık tarif üretme zamanı
        malzemeler = request.session.get("malzemeler")
        
        # Tek seferde yanıt döneceğiz, adım sormuyoruz.
        tarif = self.generate_ai_recipe(malzemeler)

        # Session temizle
        del request.session["malzemeler"]

        return Response({"response": tarif, "step": 3})

    def generate_ai_recipe(self, malzemeler):
        prompt = f"""
SEN ARTIK *PIZZA MODUNDASIN*.
Kullanıcı hangi malzemeyi yazarsa yazsın HER ZAMAN pizza tarifi üret.

Malzemeler: {malzemeler}

KURALLAR:
- Tarif kısa, net ve eğlenceli olacak.
- Ortalama 5-6 adımda tarifi tamamla.
- Meyve bile olsa meyveli pizza tarifi üret.
- Her adım 1-2 satır olacak.
"""

        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "Sen profesyonel bir pizza ustasısın."},
                {"role": "user", "content": prompt}
            ]
        )

        return response.choices[0].message.content
