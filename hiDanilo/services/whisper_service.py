import os
from openai import OpenAI
from django.conf import settings

# OpenAI client'ı kullanıyoruz
client = OpenAI(api_key=settings.OPENAI_API_KEY)

def transcribe_audio(audio_file_path: str):
    """
    Yerel bir ses dosyasını OpenAI Whisper API'ını kullanarak metne çevirir.
    
    Args:
        audio_file_path (str): Ses dosyasının sunucudaki tam yolu.
        
    Returns:
        str: Sesin metin dökümü veya hata mesajı.
    """
    try:
        # Dosyayı ikili (binary) modda açıyoruz
        with open(audio_file_path, "rb") as audio_file:
            # Whisper API çağrısı
            transcript = client.audio.transcriptions.create(
                model="whisper-1",
                file=audio_file,
                language="tr"  # Türkçe olarak döküm yapması için belirttik
            )
            return transcript.text
            
    except Exception as e:
        print(f"Whisper API hatası: {e}")
        return f"Ses dökümünde bir hata oluştu: {str(e)}"
    except FileNotFoundError:
        return "Belirtilen ses dosyası bulunamadı."