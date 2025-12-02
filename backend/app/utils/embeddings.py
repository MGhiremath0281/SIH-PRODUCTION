import google.generativeai as genai

# DIRECTLY CONFIGURE API KEY HERE
GEMINI_API_KEY = "AIzaSyBXv_I890CXl78a-_h0cFo1NYMvyS3XeEc"
genai.configure(api_key=GEMINI_API_KEY)

def embed_text(text: str):
    """
    Generate embeddings using Gemini text-embedding-004.
    NO GenerativeModel. No heavy loading.
    Fast and correct.
    """
    if not text or len(text.strip()) < 3:
        return []

    try:
        result = genai.embed_content(
            model="models/text-embedding-004",
            content=text
        )
        return result["embedding"]
    except Exception as e:
        print("Embedding Error:", e)
        return []
