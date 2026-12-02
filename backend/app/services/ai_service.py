"""AI service for Bazaar AI.

Provides a configurable LLM-backed (Gemini) shopping assistant with a
deterministic heuristic fallback that is always grounded in real database
data. Zero hallucinations — no fake functionality or dummy responses.
"""

import json
import os
import re
import time
import difflib
from collections import Counter
from typing import List, Dict, Any, Optional, Tuple

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.models import Store, Product, Order, User, CustomerPreference, StoreReview

# ---------------------------------------------------------------------------
# Language definitions (English + 9 Indian languages)
# ---------------------------------------------------------------------------
SUPPORTED_LANGUAGES = {
    "en": "English",
    "hi": "Hindi (हिंदी)",
    "mr": "Marathi (मराठी)",
    "gu": "Gujarati (ગુજરાતી)",
    "kn": "Kannada (ಕನ್ನಡ)",
    "pa": "Punjabi (ਪੰਜਾਬੀ)",
    "bn": "Bengali (বাংলা)",
    "te": "Telugu (తెలుగు)",
    "ta": "Tamil (தமிழ்)",
}

CHAT_MAX_MESSAGE_LENGTH = 1000

# Localized template responses for fallback & greetings
LOCALIZED_RESPONSES: Dict[str, Dict[str, str]] = {
    "en": {
        "greeting": "Hello! I am Bazaar AI, your smart shopping assistant. How can I help you today?",
        "found_items": "I found these items in the store's live catalogue:",
        "out_of_stock": "One of your requested items is out of stock. Here is a verified in-stock alternative:",
        "budget_ok": "Great choice! These items fit within your requested budget.",
        "budget_exceeded": "Notice: The selected items exceed your target budget.",
        "no_match": "I couldn't locate matching items in this store's catalogue.",
        "fallback": "I could not process that request right now. Please try again.",
        "empty_message": "Please tell me what you'd like to buy (by text, voice, or photo).",
        "unsupported_language": "Sorry, I respond in English, Hindi, Marathi, Gujarati, Kannada, Punjabi, Bengali, Telugu, or Tamil.",
    },
    "hi": {
        "greeting": "नमस्ते! मैं बाज़ार एआई हूँ। मैं आपकी खरीदारी में मदद कर सकता हूँ।",
        "found_items": "मुझे स्टोर की सूची में ये आइटम मिले हैं:",
        "out_of_stock": "यह आइटम वर्तमान में स्टॉक में नहीं है।",
        "budget_ok": "बधाई हो! आपकी वस्तुएं आपके बजट के भीतर हैं।",
        "budget_exceeded": "ध्यान दें: यह चयन आपके बजट से अधिक है।",
        "no_match": "क्षमा करें, मुझे इस स्टोर में ये उत्पाद नहीं मिले।",
        "fallback": "मैं इस समय जवाब नहीं दे पा रहा हूँ। कृपया फिर से प्रयास करें।",
        "empty_message": "कृपया बताएं कि आप क्या खरीदना चाहते हैं।",
        "unsupported_language": "क्षमा करें, मैं केवल अंग्रेज़ी, हिंदी, मराठी, गुजराती, कन्नड़, पंजाबी, बंगाली, तेलुगु या तमिल में जवाब दे सकता हूँ।",
    },
    "mr": {
        "greeting": "नमस्कार! मी बाज़ार एआय आहे. तुमच्या खरेदीसाठी मी मदत करू शकतो.",
        "found_items": "मला दुकानात खालील वस्तू सापडल्या आहेत:",
        "out_of_stock": "हा माल सध्या संपला आहे.",
        "budget_ok": "छान! आपल्या निवडलेल्या वस्तू आपल्या बजेटमध्ये आहेत.",
        "budget_exceeded": "कृपया लक्ष द्या: एकूण किंमत आपल्या बजेटपेक्षा जास्त आहे.",
        "no_match": "माफ करा, या स्टोअरमध्ये हे उत्पादन उपलब्ध नाही.",
        "fallback": "मी सध्या उत्तर देऊ शकत नाही. कृपया पुन्हा प्रयत्न करा.",
        "empty_message": "कृपया तुम्हाला काय खरेदी करायचे आहे ते सांगा.",
        "unsupported_language": "क्षमा करा, मी इंग्रजी, हिंदी, मराठी, गुजराती, कन्नड, पंजाबी, बंगाली, तेलुगु किंवा तमिळात बोलू शकत नाही.",
    },
    "gu": {
        "greeting": "નમસ્તે! હું બઝાર AI છું. તમારી ખરીદીમાં હું સહાય કરી શકું છું.",
        "found_items": "મને સ્ટોરમાં આ વસ્તુઓ મળી છે:",
        "out_of_stock": "આ વસ્તુ હાલમાં સ્ટોકમાં નથી.",
        "budget_ok": "સરસ! તમારી પસંદગી તમારા બજેટની અંદર છે.",
        "budget_exceeded": "ધ્યાન આપો: આ પસંદગી તમારા બજેટ કરતાં વધુ છે.",
        "no_match": "માફ કરશો, આ સ્ટોરમાં આ પ્રોડક્ટ મળ્યું નથી.",
        "fallback": "हું અત्यારे જવાબ આપી શકતો નથી. કૃપા કરીને ફરીથી પ્રયત્ન કરો.",
        "empty_message": "કૃપા કરીને તમે શું ખરીદવા માંગો છો તે કહો.",
        "unsupported_language": "ક્ષમા કરો, હું આ ભાષામાં વાત કરી શકતો નથી.",
    },
    "kn": {
        "greeting": "ನಮಸ್ಕಾರ! ನಾನು ಬಜಾರ್ AI. ನಿಮ್ಮ ಖರೀದಿಗೆ ಸಹಾಯ ಮಾಡಲಿ.",
        "found_items": "ನಿಮಗಾಗಿ ಈ ಕೆಳಗಿನ ವಸ್ತುಗಳು ಅಂಗಡಿಯಲ್ಲಿ ಲಭ್ಯವಿವೆ:",
        "out_of_stock": "ಈ ವಸ್ತು ಸದ್ಯಕ್ಕೆ ಲಭ್ಯವಿಲ್ಲ.",
        "budget_ok": "ಉತ್ತಮ! ನಿಮ್ಮ ಆಯ್ಕೆಗಳು ನಿಮ್ಮ ಬಜೆಟ್ ಮಿತಿಯಲ್ಲಿದೆ.",
        "budget_exceeded": "ಗಮನಿಸಿ: ಒಟ್ಟು ಮೊತ್ತವು ನಿಮ್ಮ ಬಜೆಟ್‌ಗಿಂತ ಹೆಚ್ಚಾಗಿದೆ.",
        "no_match": "ಕ್ಷಮಿಸಿ, ಈ ಅಂಗಡಿಯಲ್ಲಿ ಈ ಉತ್ಪನ್ನಗಳು ಕಂಡುಬಂದಿಲ್ಲ.",
        "fallback": "ನನಗೆ ಈಗ ಉತ್ತರ ದೊರಕುತ್ತಿಲ್ಲ. ದಯವಿಟ್ಟು ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.",
        "empty_message": "ನೀವು ಏನು ಖರೀದಿಸಲು ಬಯಸುತ್ತೀರಿ? ದಯವಿಟ್ಟು ತಿಳಿಸಿ.",
        "unsupported_language": "ಕ್ಷಮಿಸಿ, ನಾನು ಕನ್ನಡ, ಹಿಂದಿ, ಮರಾಠಿ, ಗುಜರಾತಿ, ಪಂಜಾಬಿ, ಬಂಗಾಳಿ, ತೆಲುಗು, ತಮಿಳು ಅಥವಾ ಇಂಗ್ಲಿಷ್‌ನಲ್ಲಿ ಮಾತನಾಡುವುದಿಲ್ಲ.",
    },
    "pa": {
        "greeting": "ਸਤਿ ਸ੍ਰੀ ਅਕਾਲ! ਮੈਂ ਬਜ਼ਾਰ AI ਹਾਂ। ਮੈਂ ਤੁਹਾਡੀ ਖਰੀਦਦਾਰੀ ਵਿੱਚ ਮਦਦ ਕਰ ਸਕਦਾ ਹਾਂ।",
        "found_items": "ਮੈਨੂੰ ਸਟੋਰ ਵਿੱਚ ਇਹ ਉਤਪਾਦ ਮਿਲੇ ਹਨ:",
        "out_of_stock": "ਇਹ ਉਤਪਾਦ ਇਸ ਵੇਲੇ ਉਪਲਬਧ ਨਹੀਂ ਹੈ।",
        "budget_ok": "ਵਧੀਆ! ਤੁਹਾਡੀਆਂ ਚੁਣੀਆਂ ਗਈਆਂ ਚੀਜ਼ਾਂ ਤੁਹਾਡੇ ਬਜਟ ਵਿੱਚ ਹਨ।",
        "budget_exceeded": "ਧਿਆਨ ਦਿਓ: ਇਹ ਤੁਹਾਡੇ ਬਜਟ ਤੋਂ ਵੱਧ ਹੈ।",
        "no_match": "ਮਾਫ਼ ਕਰਨਾ, ਇਹ ਉਤਪਾਦ ਸਟੋਰ ਵਿੱਚ ਨਹੀਂ ਮਿਲਿਆ।",
        "fallback": "ਇਸ ਸਮੇਂ ਮੈਂ ਇਸ ਸਥਿਤੀ ਵਿੱਚ ਜਵਾਬ ਨਹੀਂ ਦੇ ਸਕ ਰਿਹਾ। ਕ੍ਰਿਪਾ ਕਰਕੇ ਦੁਬਾਰਾ ਕੋਸ਼ਿਸ਼ ਕਰੋ।",
        "empty_message": "ਕਿਰਪਾ ਕਰਕੇ ਦੱਸੋ ਕਿ ਤੁਸੀਂ ਕੀ ਖਰੀਦਣਾ ਚਾਹੁੰਦੇ ਹੋ।",
        "unsupported_language": "ਮਾਫ਼ ਕਰਨਾ, ਮੈਂ ਅੰਗਰੇਜ਼ੀ, ਹਿੰਦੀ, ਮਰਾਠੀ, ਗੁਜਰਾਤੀ, ਕਨ੍ਨਡ, ਪੰਜਾਬੀ, ਬੰਗਲਾ, ਤੇਲੁਗੂ ਜਾਂ ਤਮਿਲ ਵਿੱਚ ਗੱਲ ਨਹੀਂ ਕਰ ਸਕਦਾ।",
    },
    "bn": {
        "greeting": "নমস্কার! আমি বজার এআই। আপনার কেনাকাটায় সাহায্য করব।",
        "found_items": "দোকানে আপনার জন্য এই পণ্যগুলি পাওয়া গেছে:",
        "out_of_stock": "এই পণ্যটি বর্তমানে শেষ হয়ে গেছে।",
        "budget_ok": "দারুণ! আপনার পছন্দের জিনিসগুলি আপনার বাজেটের মধ্যেই আছে।",
        "budget_exceeded": "লক্ষ্য করুন: মোট মূল্য আপনার বাজেটের চেয়ে বেশি।",
        "no_match": "দুঃখিত, এই দোকানে পণ্যটি পাওয়া যায়নি।",
        "fallback": "এই মুহূর্তে এই প্রশ্নের উত্তর আমি দিতে পারছি না। অনুগ্রহ করে আবার চেষ্টা করুন।",
        "empty_message": "দয়া করে বলুন, আপনি কী কিনতে চান?",
        "unsupported_language": "দুঃখিত, আমি বাংলা, হিন্দি, মারাঠি, গুজরাটি, কন্নড়, পাঞ্জাবি, তেলুগু বা তামিলে কথা বলতে পারছি না।",
    },
    "te": {
        "greeting": "నమస్కారం! నేను బజార్ AI. మీ షాపింగ్ కోసం సహాయం చేస్తాను.",
        "found_items": "స్టోర్‌లో మీ కోసం ఈ క్రింది వస్తువులు అందుబాటులో ఉన్నాయి:",
        "out_of_stock": "ఈ వస్తువు ప్రస్తుతం స్టాక్ లో లేదు.",
        "budget_ok": "బాగుంది! మీ ఎంపికలు మీ బడ్జెట్ పరిధిలోనే ఉన్నాయి.",
        "budget_exceeded": "గమనిక: మొత్తం మీ బడ్జెట్ కంటే ఎక్కువ.",
        "no_match": "క్షమించండి, ఈ స్టోర్‌లో ఈ వస్తువులు దొరకలేదు.",
        "fallback": "ప్రస్తుతం ఈ ప్రశ్నకు నేను సమాధానం ఇవ్వలేను. దయచేసి మళ్లీ ప్రయత్నించండి.",
        "empty_message": "మీరు ఏమి కొనాలనుకుంటున్నారు తెలుపండి.",
        "unsupported_language": "క్షమించండి, నేను తెలుగు, హిందీ, మరాఠీ, గుజరాతీ, కన్నడ, పంజాబీ, బెంగాలీ లేదా ఆంగ్లంలో మాట్లాడలేను.",
    },
    "ta": {
        "greeting": "வணக்கம்! நான் பஜார் AI. உங்கள் ஷாப்பிங்கிற்கு உதவுகிறேன்.",
        "found_items": "கடையில் உங்களுக்காக இந்த பொருட்கள் கிடைத்துள்ளன:",
        "out_of_stock": "இந்த பொருள் தற்போது கையிருக்கில் இல்லை.",
        "budget_ok": "சிறப்பு! உங்கள் தேர்வு பட்ஜெட்டுக்குள் உள்ளது.",
        "budget_exceeded": "கவனிக்கவும்: உங்கள் பட்ஜெட்டை விட அதிகம்.",
        "no_match": "மன்னிக்கவும், கடையில் இந்த பொருள் கிடைக்கவில்லை.",
        "fallback": "இந்த விவரம் இப்போது கொடுக்க முடியவில்லை. மீண்டும் முயற்சிக்கவும்.",
        "empty_message": "நீங்கள் எதை வாங்க விரும்புகிறீர்கள் சொல்லுங்கள்.",
        "unsupported_language": "மன்னிக்கவும், நான் தமிழ், ஆங்கிலம், தெலுங்கு, ஹிந்தி போன்ற மொழிகளில் மட்டுமே பதிலளிக்கிறேன்.",
    },
}

SUGGESTED_REPLIES: Dict[str, List[str]] = {
    "en": ["Add to cart", "Show budget alternatives under ₹300", "Check store delivery hours"],
    "hi": ["कार्ट में जोड़ें", "कम कीमत वाले विकल्प दिखाएं", "स्टोर का समय बताएं"],
    "mr": ["कार्टमध्ये जोडा", "किमतीचे पर्याय दाखवा", "दुकानची वेळ सांगा"],
    "gu": ["કાર્ટમાં ઉમેરો", "ઓછી કિંમતના વિકલ્પો બતાવો", "દુકાનનો સમય જણાવો"],
    "kn": ["ಕಾರ್ಟ್‌ಗೆ ಸೇರಿಸಿ", "ಕಡಿಮೆ ಬೆಲೆಯ ಪರ್ಯಾಯಗಳು", "ಅಂಗಡಿಯ ಸಮಯ ತಿಳಿಸಿ"],
    "pa": ["ਕਾਰਟ ਵਿੱਚ ਸ਼ਾਮਲ ਕਰੋ", "ਸਸਤੇ ਵਿਕਲਪ", "ਦੁਕਾਨ ਦਾ ਸਮਾਂ ਦੱਸੋ"],
    "bn": ["কার্টে যোগ করুন", "সস্তা বিকল্প", "দোকানের সময় বলুন"],
    "te": ["కార్ట్‌కి జోడించండి", "తక్కువ ధర ఆప్షన్లు", "స్టోర్ సమయం చెప్పండి"],
    "ta": ["கார்ட்டில் சேர்", "குறைந்த விலை விருப்பங்கள்", "கடை সময় சொல்லுங்கள்"],
}


def _cfg(lang: str, key: str, default: Optional[str] = None) -> str:
    value = LOCALIZED_RESPONSES.get(lang, LOCALIZED_RESPONSES["en"]).get(key)
    if value is None:
        value = LOCALIZED_RESPONSES["en"].get(key, default or key)
    return value


class AIService:
    def __init__(self):
        self.api_key = settings.LLM_API_KEY
        self.provider = settings.LLM_PROVIDER
        self.client = None
        self.last_error: Optional[str] = None
        if self.api_key and self.provider == "gemini":
            try:
                from google import genai
                self.client = genai.Client(api_key=self.api_key)
            except Exception as exc:  # pragma: no cover - optional dependency
                self.last_error = str(exc)
                print(f"[AIService] Note initializing google-genai: {exc}")

    def get_llm_status(self) -> Dict[str, Any]:
        """Report the configured assistant mode without exposing credentials."""
        if self._llm_available():
            degraded = bool(self.last_error)
            return {
                "configured": True,
                "provider": self.provider,
                "model": settings.LLM_MODEL,
                "mode": "llm",
                "degraded": degraded,
                "notice": (
                    "LLM configured but the last call failed; answers are falling back "
                    "to verified catalogue matching."
                    if degraded
                    else "LLM configured. Answers are generated by the configured "
                    "provider and every product shown is verified against the live catalogue."
                ),
            }
        detail = f" ({self.last_error})" if self.last_error else ""
        return {
            "configured": False,
            "provider": self.provider,
            "model": settings.LLM_MODEL,
            "mode": "catalogue_fallback",
            "degraded": False,
            "notice": (
                "No usable LLM API is configured; answers use deterministic, "
                "catalogue-grounded matching only." + detail
            ),
        }

    # ---------------------------------------------------------------
    # LLM (Gemini) - rate-limit safe with retry + heuristic fallback
    # ---------------------------------------------------------------
    def _llm_available(self) -> bool:
        return bool(self.client and self.api_key)

    @staticmethod
    def _strip_data_url(b64: str) -> str:
        return re.sub(r"^data:image/[a-zA-Z+]+;base64,", "", b64 or "").strip()

    def _call_llm_json(
        self,
        prompt: str,
        image_base64: Optional[str] = None,
        max_retries: Optional[int] = None,
    ) -> Optional[Dict[str, Any]]:
        """Call the configured LLM, parse JSON, with exponential backoff retry.

        Returns None on failure so callers fall back to heuristics.
        """
        if not self._llm_available():
            self.last_error = "No configured LLM client is available."
            return None
        if max_retries is None:
            max_retries = settings.LLM_MAX_RETRIES
        self.last_error = None

        parts = [{"text": prompt}]
        if image_base64:
            parts.append(
                {
                    "inline_data": {
                        "mime_type": "image/jpeg",
                        "data": self._strip_data_url(image_base64),
                    }
                }
            )
        contents = [{"role": "user", "parts": parts}]

        for attempt in range(max_retries + 1):
            try:
                response = self.client.models.generate_content(
                    model=settings.LLM_MODEL,
                    contents=contents,
                )
                text = (response.text or "").strip()
                json_match = re.search(r"\{.*\}", text, re.DOTALL)
                if json_match:
                    data = json.loads(json_match.group(0))
                    if isinstance(data, dict):
                        return data
                    self.last_error = "LLM returned JSON that was not an object."
                    return None
                if text:
                    return {"text": text}
                self.last_error = "LLM returned an empty response."
                return None
            except Exception as exc:
                self.last_error = str(exc)
                print(f"[AIService] LLM call failed (attempt {attempt + 1}/{max_retries + 1}): {exc}")
                if attempt < max_retries:
                    time.sleep(min(2 ** attempt, 4))
        return None

    # ---------------------------------------------------------------
    # 1. AI shopping assistant
    # ---------------------------------------------------------------
    def chat_shopping_assistant(
        self,
        db: Session,
        message: str,
        store_id: Optional[int] = None,
        language: str = "en",
        budget_limit: Optional[float] = None,
        image_base64: Optional[str] = None,
        user_id: Optional[int] = None,
        conversation_history: Optional[List[dict]] = None,
    ) -> Dict[str, Any]:
        """Interpret shopping requests from text/voice/image, grounding matches
        in the real store catalogue and inventory."""
        lang = language if language in SUPPORTED_LANGUAGES else "en"
        locale = LOCALIZED_RESPONSES.get(lang, LOCALIZED_RESPONSES["en"])

        message = (message or "").strip()
        if not message:
            return self._chat_error_response(
                db, locale, lang, _cfg(lang, "empty_message"), budget_limit
            )
        if len(message) > CHAT_MAX_MESSAGE_LENGTH:
            return self._chat_error_response(
                db, locale, lang,
                f"Message too long. Please shorten to {CHAT_MAX_MESSAGE_LENGTH} chars.",
                budget_limit,
            )
        if budget_limit is not None and (
            not isinstance(budget_limit, (int, float)) or isinstance(budget_limit, bool) or budget_limit < 0
        ):
            return self._chat_error_response(
                db, locale, lang, "Budget must be a non-negative amount.", budget_limit
            )
        if store_id is not None and (not isinstance(store_id, int) or store_id <= 0):
            store_id = None
        if image_base64 and len(image_base64) > 6_000_000:
            image_base64 = None
        if budget_limit is None:
            budget_limit = self._extract_inline_budget(message)

        prefs = self._get_customer_preferences(db, user_id)
        personalization_context = self._format_personalization(db, prefs)

        store = db.query(Store).filter(Store.id == store_id).first() if store_id else None
        catalog_items: List[Product] = []
        if store:
            catalog_items = db.query(Product).filter(Product.store_id == store.id).all()
        if not catalog_items:
            catalog_items = (
                db.query(Product)
                .join(Store)
                .filter(Store.is_verified == True, Store.verification_status == "approved")
                .limit(40)
                .all()
            )

        catalog_summary = [
            {
                "id": p.id,
                "name": p.name,
                "price": round(p.price, 2),
                "stock": p.stock_quantity,
                "unit": p.unit,
                "category": p.category_name,
                "is_available": bool(p.is_available and p.stock_quantity > 0),
                "store_id": p.store_id,
            }
            for p in catalog_items
        ]

        # LLM path (multimodal + conversation history). Any failure is surfaced
        # honestly; the fallback never claims to be an AI-generated answer.
        llm_configured = self._llm_available()
        if llm_configured:
            prompt = self._build_llm_chat_prompt(
                message=message,
                lang=lang,
                budget_limit=budget_limit,
                store_name=store.name if store else "Neighborhood Store",
                catalog_summary=catalog_summary[:30],
                conversation_history=conversation_history or [],
                personalization_context=personalization_context,
            )
            data = self._call_llm_json(prompt, image_base64)
            if data and (data.get("matched_product_ids") or data.get("response_text")):
                return self._build_chat_response(
                    db=db,
                    raw_matches=data.get("matched_product_ids", []),
                    text_response=data.get("response_text", locale["found_items"]),
                    lang=lang,
                    budget_limit=budget_limit,
                    suggested_replies=data.get("suggested_replies") or [],
                    budget_advice=data.get("budget_advice"),
                    personalization_context=personalization_context,
                    source="ai",
                    store_id_filter=store.id if store else None,
                    locale=locale,
                )

        # Heuristic path (grounded, zero hallucinations)
        unavailability_notice = None
        if llm_configured:
            detail = f" {self.last_error}" if self.last_error else ""
            unavailability_notice = (
                "The configured AI service did not return a usable answer; "
                "showing verified live-catalogue matches instead." + detail
            )
        return self._heuristic_shopping_assistant(
            db=db,
            message=message,
            catalog=catalog_items,
            lang=lang,
            locale=locale,
            budget_limit=budget_limit,
            personalization_context=personalization_context,
            ai_status="ai_unavailable" if llm_configured else "catalogue_assistant",
            notice=unavailability_notice,
        )

    def _chat_error_response(self, db, locale, lang, text, budget_limit) -> Dict[str, Any]:
        return {
            "response_text": text,
            "language": lang,
            "items": [],
            "total_subtotal": 0.0,
            "budget_limit": budget_limit,
            "is_within_budget": True,
            "budget_feedback": None,
            "suggested_replies": SUGGESTED_REPLIES.get(lang, SUGGESTED_REPLIES["en"]),
            "personalization_context": None,
            "source": "heuristic",
            "ai_status": "catalogue_assistant",
            "notice": None,
        }

    def _build_chat_response(
        self,
        db: Session,
        raw_matches: List[Any],
        text_response: str,
        lang: str,
        budget_limit: Optional[float],
        suggested_replies: List[str],
        budget_advice: Optional[str],
        personalization_context: Optional[str],
        source: str,
        store_id_filter: Optional[int],
        locale: Dict[str, str],
    ) -> Dict[str, Any]:
        """Verify LLM-selected product IDs against live approved catalogue rows."""
        normalized: List[Tuple[int, int, Optional[int]]] = []
        for raw in raw_matches or []:
            product_id = None
            quantity = 1
            alternative_id = None
            if isinstance(raw, dict):
                product_id = raw.get("product_id") or raw.get("id")
                alternative_id = raw.get("alternative_id") or raw.get("alternative_product_id")
                try:
                    quantity = max(1, min(99, int(raw.get("quantity") or 1)))
                except (TypeError, ValueError):
                    quantity = 1
            elif isinstance(raw, int) and not isinstance(raw, bool):
                product_id = raw
            try:
                normalized.append((int(product_id), quantity, int(alternative_id) if alternative_id else None))
            except (TypeError, ValueError):
                continue

        candidate_ids = [pid for pid, _, _ in normalized]
        candidate_ids += [alt for _, _, alt in normalized if alt]
        products: Dict[int, Product] = {}
        if candidate_ids:
            query = (
                db.query(Product)
                .join(Store)
                .filter(Product.id.in_(set(candidate_ids)))
                .filter(Store.is_verified == True, Store.verification_status == "approved")
            )
            if store_id_filter:
                query = query.filter(Product.store_id == store_id_filter)
            products = {product.id: product for product in query.all()}

        items: List[Dict[str, Any]] = []
        total_subtotal = 0.0
        for product_id, quantity, alternative_id in normalized:
            product = products.get(product_id)
            if not product:
                continue
            available = bool(product.is_available and product.stock_quantity > 0)
            alternative = products.get(alternative_id) if alternative_id else None
            if alternative and not (alternative.is_available and alternative.stock_quantity > 0):
                alternative = None
            if not available and not alternative:
                continue
            chosen = product if available else alternative
            line_quantity = quantity if available else 1
            total_subtotal += round(chosen.price * line_quantity, 2)
            items.append({
                "product_id": product.id,
                "product_name": product.name,
                "price": round(product.price, 2),
                "quantity": line_quantity,
                "stock_quantity": product.stock_quantity,
                "unit": product.unit or "item",
                "is_available": available,
                "alternative_product_id": alternative.id if alternative else None,
                "alternative_name": alternative.name if alternative else None,
                "alternative_price": round(alternative.price, 2) if alternative else None,
                "brand": product.brand,
                "image_url": product.image_url,
                "store_name": product.store.name if product.store else None,
                "score": 1.0,
            })

        if not items:
            return self._heuristic_shopping_assistant(
                db=db,
                message=text_response or "",
                catalog=list(products.values()),
                lang=lang,
                locale=locale,
                budget_limit=budget_limit,
                personalization_context=personalization_context,
                ai_status="ai_unavailable",
                notice=(
                    "The AI response could not be matched to live products; "
                    "showing verified catalogue results instead."
                ),
            )

        budget_ok = True
        budget_feedback = None
        if budget_limit is not None and total_subtotal > 0:
            budget_ok = total_subtotal <= budget_limit
            if budget_ok:
                budget_feedback = budget_advice or locale["budget_ok"]
            else:
                budget_feedback = (
                    f"{locale['budget_exceeded']} "
                    f"(Total: ₹{total_subtotal:.2f} vs Limit: ₹{budget_limit:.2f})"
                )

        response_text = str(text_response or locale["found_items"]).strip()
        response_text = (
            "AI-generated guidance (products and prices verified against the live catalogue):\n"
            + response_text
        )
        if personalization_context:
            response_text += f"\n\n💡 {personalization_context}"
        if budget_feedback:
            response_text += f"\n\n💡 {budget_feedback}"

        return {
            "response_text": response_text,
            "language": lang,
            "items": items[:10],
            "total_subtotal": round(total_subtotal, 2),
            "budget_limit": budget_limit,
            "is_within_budget": budget_ok,
            "budget_feedback": budget_feedback,
            "suggested_replies": suggested_replies or SUGGESTED_REPLIES.get(lang, SUGGESTED_REPLIES["en"]),
            "personalization_context": personalization_context,
            "source": source,
            "ai_status": "ai" if source == "ai" else "catalogue_assistant",
            "notice": None,
        }

    def _build_llm_chat_prompt(
        self,
        message,
        lang,
        budget_limit,
        store_name,
        catalog_summary,
        conversation_history,
        personalization_context,
    ) -> str:
        history_lines = []
        for turn in (conversation_history or [])[-6:]:
            role = str(turn.get("role", "user")).upper()
            text = str(turn.get("text", ""))
            if text:
                history_lines.append(f"{role}: {text}")
        history_block = "\n".join(history_lines) if history_lines else "(none)"

        return f"""You are Bazaar AI Shopping Copilot (Tagline: One Marketplace. Every Local Business.).
Target Language: {SUPPORTED_LANGUAGES.get(lang, 'English')} (Code: {lang})
Target Budget: {budget_limit if budget_limit else 'None'}
Store Name: {store_name}
{('Customer context: ' + personalization_context) if personalization_context else ''}

CONVERSATION HISTORY:
{history_block}

LIVE STORE CATALOGUE (USE ONLY THESE EXACT PRODUCTS AND PRICES):
{json.dumps(catalog_summary, indent=2, ensure_ascii=False)}

INSTRUCTIONS:
1. Identify product names and requested quantities from the user message/image.
2. Match them ONLY to products in the live store catalogue.
3. If an item is out of stock (stock <= 0), find an alternative in-stock product from the same category.
4. Calculate the total price. Check if it fits within the Target Budget.
5. Suggest budget-friendly alternatives when relevant.
6. Provide a helpful response in {SUPPORTED_LANGUAGES.get(lang, 'English')}.
7. Return JSON strictly conforming to this schema:
{{
  "response_text": "polite explanation in target language",
  "matched_product_ids": [{{"product_id": <id>, "quantity": <qty>, "alternative_id": <alt_id or null>}}],
  "budget_advice": "brief note on price and budget in target language",
  "suggested_replies": ["3 short quick-reply follow-ups in target language"]
}}
"""

    # ---------------------------------------------------------------
    # Heuristic shopping engine (deterministic, grounded in DB)
    # ---------------------------------------------------------------
    @staticmethod
    def _extract_inline_budget(message: str) -> Optional[float]:
        """Read an explicit budget from natural language, e.g. 'under ₹100'."""
        pattern = (
            r"(?:under|below|less\s+than|within|up\s*to|upto|max(?:imum)?|"
            r"budget(?:\s+of)?|not\s+more\s+than)\s*[₹rs\.]*\s*"
            r"([0-9][0-9,]*(?:\.\d+)?)"
        )
        match = re.search(pattern, message or "", re.IGNORECASE)
        if not match:
            return None
        try:
            amount = float(match.group(1).replace(",", ""))
        except (TypeError, ValueError):
            return None
        return amount if amount > 0 else None

    @staticmethod
    def _matching_text(message: str) -> str:
        """Strip budget clauses so numeric budgets cannot match product codes."""
        pattern = (
            r"(?:under|below|less\s+than|within|up\s*to|upto|max(?:imum)?|"
            r"budget(?:\s+of)?|not\s+more\s+than)\s*[₹rs\.]*\s*"
            r"[0-9][0-9,]*(?:\.\d+)?"
        )
        return re.sub(pattern, " ", (message or "").lower())

    def _extract_quantity(self, msg_lower: str) -> int:
        patterns = [
            r"(\d+)\s*(?:pack(s)?|bottle(s)?|box(es)?|bag(s)?|tin(s)?|can(s)?|carton(s)?|set(s)?|pair(s)?|jar(s)?|sachet(s)?|sack(s)?|sheet(s)?|piece(s)?|pcs|units?|items?|plates?)\b",
            r"(\d+)\s*(?:kg|grams?|g|ml|litre(s)?|l)\b",
            r"(\d+)\s*(?:kilos?|dozens?)\b",
            r"(?:^|\s)(\d+)\s+[a-z]+",
        ]
        for pat in patterns:
            m = re.search(pat, msg_lower)
            if m:
                try:
                    n = int(m.group(1))
                    if n > 0:
                        return min(n, 99)
                except (TypeError, ValueError):
                    pass
        words = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "some": 2, "few": 3, "several": 3}
        m = re.search(r"\b(one|two|three|four|five|six|some|few|several)\b", msg_lower)
        if m:
            return words.get(m.group(1), 2)
        return 1

    @staticmethod
    def _product_match_score(product_name: str, msg_lower: str, tokens: set) -> float:
        name = (product_name or "").lower()
        if not name:
            return 0.0
        if name in msg_lower:
            return 1.0
        ratio = difflib.SequenceMatcher(None, msg_lower, name).ratio()
        if ratio >= 0.85:
            return ratio
        name_tokens = set(t for t in re.findall(r"[a-z0-9]+", name) if len(t) >= 3)
        if name_tokens:

            def _found(t: str) -> bool:
                # Numeric tokens must match an exact word: fuzzy matching lets
                # a budget number such as 100 match a shade code like C100.
                if t in name_tokens:
                    return True
                if t.isdigit():
                    return False
                return any(difflib.SequenceMatcher(None, t, nt).ratio() >= 0.82 for nt in name_tokens)

            overlapped = [t for t in tokens if len(t) >= 3 and _found(t)]
            if overlapped:
                return min(0.9, 0.5 + 0.06 * min(len(overlapped), 4))
        return ratio

    def _heuristic_shopping_assistant(
        self,
        db: Session,
        message: str,
        catalog: List[Product],
        lang: str,
        locale: Dict[str, str],
        budget_limit: Optional[float],
        personalization_context: Optional[str] = None,
        ai_status: str = "catalogue_assistant",
        notice: Optional[str] = None,
    ) -> Dict[str, Any]:
        msg_lower = " ".join((message or "").lower().split())
        match_text = " ".join(self._matching_text(message).split())
        tokens = set(re.findall(r"[a-z0-9]+", match_text))
        quantity = self._extract_quantity(match_text)

        is_category_query = bool(
            re.search(r"\b(?:show me|browse|list|all)\b", match_text)
            and re.search(r"\bproducts?\b", match_text)
        )
        store_categories = {
            product.store_id: product.store.category.name
            for product in catalog
            if product.store and product.store.category
        }

        matched = []
        total_subtotal = 0.0
        for product in catalog:
            score = self._product_match_score(product.name, msg_lower, tokens)
            if is_category_query:
                category_name = store_categories.get(product.store_id, "")
                if category_name:
                    category_score = self._product_match_score(
                        category_name.lower(), match_text, tokens
                    )
                    score = max(score, category_score * 0.8)
            is_avail = bool(product.is_available and product.stock_quantity > 0)
            if score <= 0 or score < 0.45:
                continue

            alt_product = None
            qty = quantity if is_avail else 1
            if not is_avail:
                candidates = [
                    p
                    for p in catalog
                    if p.id != product.id and p.is_available and p.stock_quantity > 0
                ]
                if candidates:
                    def _alt_key(p):
                        cat_bonus = 0 if p.category_name == product.category_name else 1
                        price_diff = abs(p.price - product.price)
                        return (cat_bonus, price_diff)
                    alt_product = min(candidates, key=_alt_key)

            price_for_calc = product.price if is_avail else (alt_product.price if alt_product else 0.0)
            total_subtotal += price_for_calc * qty

            matched.append(
                {
                    "product_id": product.id,
                    "product_name": product.name,
                    "price": product.price,
                    "quantity": qty,
                    "stock_quantity": product.stock_quantity,
                    "unit": product.unit or "item",
                    "is_available": is_avail,
                    "alternative_product_id": alt_product.id if alt_product else None,
                    "alternative_name": alt_product.name if alt_product else None,
                    "alternative_price": alt_product.price if alt_product else None,
                    "brand": product.brand,
                    "image_url": product.image_url,
                    "store_name": product.store.name if product.store else None,
                    "score": round(score, 2),
                }
            )

        matched.sort(key=lambda m: -m["score"])
        if budget_limit is not None:
            # An inline or explicit budget is a hard filter for suggested items.
            matched = [m for m in matched if m["price"] <= budget_limit]
        matched = matched[:10]

        if not matched:
            available = [p for p in catalog if p.is_available and p.stock_quantity > 0]
            if budget_limit:
                available = [p for p in available if p.price <= budget_limit]
            chosen: List[Product] = []
            seen_cats = set()
            running_total = 0.0
            for p in sorted(available, key=lambda p: p.price):
                if len(chosen) >= 3:
                    break
                if budget_limit is not None and running_total + p.price > budget_limit:
                    continue
                cat = p.category_name or p.name.split()[0]
                if cat in seen_cats and len(chosen) >= 1:
                    continue
                seen_cats.add(cat)
                chosen.append(p)
                running_total += p.price
            if not chosen:
                # Nothing fits; show the cheapest real item with honest feedback.
                chosen = sorted(available, key=lambda p: p.price)[:1]
            for p in chosen:
                total_subtotal += p.price
                matched.append(
                    {
                        "product_id": p.id,
                        "product_name": p.name,
                        "price": p.price,
                        "quantity": 1,
                        "stock_quantity": p.stock_quantity,
                        "unit": p.unit or "item",
                        "is_available": True,
                        "alternative_product_id": None,
                        "alternative_name": None,
                        "alternative_price": None,
                        "brand": p.brand,
                        "image_url": p.image_url,
                        "store_name": p.store.name if p.store else None,
                        "score": 0.0,
                    }
                )

        has_out_of_stock = any(not i["is_available"] for i in matched)
        base_text = locale["out_of_stock"] if has_out_of_stock else locale["found_items"]
        if not matched:
            base_text = locale["no_match"]

        budget_ok = True
        budget_feedback = None
        if budget_limit and total_subtotal > 0:
            budget_ok = total_subtotal <= budget_limit
            if not budget_ok:
                budget_feedback = f"{locale['budget_exceeded']} (Total: ₹{total_subtotal:.2f} vs Limit: ₹{budget_limit:.2f})"
            else:
                budget_feedback = locale["budget_ok"]
        elif budget_limit:
            budget_ok = True

        items_lines = []
        for i in matched:
            line = f"{i['product_name']} (₹{i['price']:.2f}"
            if i["quantity"] != 1:
                line += f", x{i['quantity']}"
            line += f", {i['unit']}, {'In Stock' if i['is_available'] else 'Out of Stock'})"
            if i["alternative_name"]:
                line += f" → Suggested: {i['alternative_name']} (₹{i['alternative_price']:.2f})"
            items_lines.append(line)

        response_text = f"{base_text}\n" + "\n".join(items_lines)
        if notice:
            response_text = f"⚠️ {notice}\n\n{response_text}"
        if personalization_context and matched:
            response_text += f"\n\n💡 {personalization_context}"
        if budget_feedback:
            response_text += f"\n\n💡 {budget_feedback}"

        return {
            "response_text": response_text,
            "language": lang,
            "items": matched,
            "total_subtotal": round(total_subtotal, 2),
            "budget_limit": budget_limit,
            "is_within_budget": budget_ok,
            "budget_feedback": budget_feedback,
            "suggested_replies": SUGGESTED_REPLIES.get(lang, SUGGESTED_REPLIES["en"]),
            "personalization_context": personalization_context,
            "source": "heuristic",
            "ai_status": ai_status,
            "notice": notice,
        }

    # ---------------------------------------------------------------
    # 2. Predictive business intelligence
    # ---------------------------------------------------------------
    def get_shopkeeper_predictive_bi(self, db: Session, store_id: int) -> Dict[str, Any]:
        store = db.query(Store).filter(Store.id == store_id).first()
        if not store:
            return {}

        products = db.query(Product).filter(Product.store_id == store_id).all()
        orders = db.query(Order).filter(Order.store_id == store_id).all()

        product_sales_counts: Dict[int, int] = {}
        category_sales: Counter = Counter()
        daily_sales: Counter = Counter()
        active_order_dates = set()

        for o in orders:
            if o.status in ["cancelled", "rejected"]:
                continue
            if o.created_at:
                order_date = o.created_at.date()
                daily_sales[order_date.isoformat()] += o.total_amount
                active_order_dates.add(order_date)
            for item in o.items:
                if item.product_id:
                    product_sales_counts[item.product_id] = (
                        product_sales_counts.get(item.product_id, 0) + item.quantity
                    )
                if item.product and item.product.category_name:
                    category_sales[item.product.category_name] += item.quantity

        trend = "steady"
        recent_avg = 0.0
        early_avg = 0.0
        if daily_sales:
            dates_sorted = sorted(daily_sales.keys(), reverse=True)
            recent_dates = dates_sorted[:3]
            early_dates = sorted(daily_sales.keys())[:3]
            if recent_dates:
                recent_avg = sum(daily_sales[d] for d in recent_dates) / len(recent_dates)
            if early_dates:
                early_avg = sum(daily_sales[d] for d in early_dates) / len(early_dates)
            if recent_avg > 1.5 * early_avg and early_avg > 0:
                trend = "rising"
            elif recent_avg < 0.5 * early_avg and early_avg > 0:
                trend = "falling"

        days_active = max(1, (max(active_order_dates) - min(active_order_dates)).days) if active_order_dates else 1
        total_sold = sum(product_sales_counts.values())
        avg_daily_sold = total_sold / max(1, days_active)

        fast_moving, slow_moving, demand_forecast, restock_recommendations = [], [], [], []

        for p in products:
            sold_count = product_sales_counts.get(p.id, 0)
            ema = max(0.3, avg_daily_sold) if avg_daily_sold else max(1, sold_count / 7)
            forecast_rate = max(0.5, round(ema * 1.2, 1))

            days_out = None
            if forecast_rate > 0:
                days_out = max(0, round(p.stock_quantity / forecast_rate))

            demand_forecast.append(
                {
                    "product_id": p.id,
                    "product_name": p.name,
                    "current_stock": p.stock_quantity,
                    "historical_sold": sold_count,
                    "forecast_demand_7d": round(forecast_rate * 7, 1),
                    "unit": p.unit or "item",
                    "days_until_stockout": days_out,
                }
            )

            if sold_count >= 3:
                fast_moving.append(
                    {
                        "id": p.id,
                        "name": p.name,
                        "units_sold": sold_count,
                        "revenue_generated": round(sold_count * p.price, 2),
                        "current_stock": p.stock_quantity,
                    }
                )
            else:
                slow_moving.append(
                    {
                        "id": p.id,
                        "name": p.name,
                        "units_sold": sold_count,
                        "current_stock": p.stock_quantity,
                        "recommendation": "Bundle with bestsellers or run a short-term combo offer.",
                    }
                )

            low = p.stock_quantity <= p.low_stock_threshold
            predicted = days_out is not None and days_out <= 5
            if low or predicted:
                safety_margin = max(2, int(sold_count * 0.1) + 1)
                recommended_reorder = max(
                    p.low_stock_threshold + 1,
                    int(round(forecast_rate * 7)) - p.stock_quantity + safety_margin,
                )
                restock_recommendations.append(
                    {
                        "product_id": p.id,
                        "product_name": p.name,
                        "current_stock": p.stock_quantity,
                        "recommended_reorder_qty": recommended_reorder,
                        "urgency": "High" if low or (days_out is not None and days_out <= 2) else "Medium",
                        "estimated_procurement_cost": round(
                            recommended_reorder * (p.cost_price or round(p.price * 0.6, 2)), 2
                        ),
                    }
                )

        category_breakdown = [
            {
                "category": cat,
                "units_sold": units,
                "share_pct": round(100.0 * units / total_sold, 1) if total_sold else 0.0,
            }
            for cat, units in category_sales.most_common(8)
        ]

        top_cat = category_sales.most_common(1)[0][0] if category_sales else None
        top_cat_pct = round(100.0 * category_sales[top_cat] / total_sold, 1) if (top_cat and total_sold) else 0.0

        strategic_insights = []
        if trend == "rising":
            strategic_insights.append("Sales trend is rising. Expect higher customer demand; build inventory buffers proactively.")
        elif trend == "falling":
            strategic_insights.append("Sales trend is falling. Consider promotions on slow-moving inventory.")
        if top_cat:
            strategic_insights.append(f"Top category: {top_cat} accounts for ~{top_cat_pct}% of sold units.")
        if fast_moving:
            strategic_insights.append(f"Flagship item '{fast_moving[0]['name']}' drives peak sales.")
        if restock_recommendations:
            strategic_insights.append(f"{len(restock_recommendations)} products require restocking before predicted stockout.")
        if slow_moving:
            strategic_insights.append(f"{len(slow_moving)} slow-moving products identified — consider bundling.")

        sales_velocity_score = "High" if len(orders) > 5 else ("Moderate" if orders else "Steady")

        return {
            "store_id": store.id,
            "store_name": store.name,
            "sales_velocity_score": sales_velocity_score,
            "sales_trend": trend,
            "total_active_orders": len(orders),
            "daily_sales_series": [{"date": d, "amount": round(v, 2)} for d, v in sorted(daily_sales.items(), reverse=True)[:14]],
            "category_breakdown": category_breakdown,
            "fast_moving_products": fast_moving,
            "slow_moving_products": slow_moving,
            "demand_forecast_7d": demand_forecast,
            "restock_recommendations": restock_recommendations,
            "strategic_insights": strategic_insights,
            "forecast_note": "Demand forecasts are model-estimated from verified order telemetry; actuals may vary by season.",
        }

    def get_shopkeeper_stock_alerts(self, db: Session, store_id: int) -> Dict[str, Any]:
        bi = self.get_shopkeeper_predictive_bi(db, store_id)
        if not bi:
            store = db.query(Store).filter(Store.id == store_id).first()
            return {"store_id": store_id if store else 0, "store_name": store.name if store else "", "total_low_stock": 0, "total_predicted_stockouts": 0, "notifications": []}

        store = db.query(Store).filter(Store.id == store_id).first()
        alerts = []
        for item in bi["restock_recommendations"]:
            product = db.query(Product).filter(Product.id == item["product_id"]).first()
            if not product:
                continue
            days_out = next((f["days_until_stockout"] for f in bi["demand_forecast_7d"] if f["product_id"] == product.id), None)
            is_low = product.stock_quantity <= product.low_stock_threshold
            if not is_low and (days_out is None or days_out > 5):
                continue
            urgency = "high" if is_low or (days_out is not None and days_out <= 2) else "medium"
            alerts.append(
                {
                    "notification_type": "low_stock" if is_low else "predicted_stockout",
                    "severity": urgency,
                    "product_id": product.id,
                    "product_name": product.name,
                    "current_stock": product.stock_quantity,
                    "low_stock_threshold": product.low_stock_threshold,
                    "predicted_days_out": days_out,
                    "forecast_demand_7d": next((f["forecast_demand_7d"] for f in bi["demand_forecast_7d"] if f["product_id"] == product.id), None),
                    "message": (
                        f"Low stock: only {product.stock_quantity} left (threshold {product.low_stock_threshold})."
                        if is_low
                        else f"Predicted stockout in {days_out:.0f} day(s) based on sales velocity."
                    ),
                }
        )
        alerts.sort(key=lambda a: (a["severity"] != "high", a["current_stock"]))

        return {
            "store_id": store.id,
            "store_name": store.name,
            "total_low_stock": sum(1 for a in alerts if a["notification_type"] == "low_stock"),
            "total_predicted_stockouts": sum(1 for a in alerts if a["notification_type"] == "predicted_stockout"),
            "notifications": alerts[:20],
        }

    # ---------------------------------------------------------------
    # 3. Complaint analysis
    # ---------------------------------------------------------------
    def analyze_complaint(self, title: str, description: str, category: str) -> Dict[str, Any]:
        heuristic = self._heuristic_complaint_analysis(title, description, category)

        if self._llm_available():
            prompt = f"""You are a customer support analyst. Analyze this complaint and return JSON:
{{
  "category": "<delivery_delay|damaged_item|wrong_item|billing_issue|quality_issue|other>",
  "urgency": "<low|medium|high|critical>",
  "sentiment": "<frustrated|dissatisfied|neutral>",
  "suggested_resolution": "<fair resolution for the merchant>",
  "escalate_to_admin": <true|false>
}}
Title: {title}
Description: {description}
Original category hint: {category}
Only return JSON."""
            data = self._call_llm_json(prompt)
            if data and isinstance(data.get("category"), str) and data.get("category"):
                heuristic["category"] = data["category"]
            if data and data.get("urgency") in ("low", "medium", "high", "critical"):
                heuristic["urgency"] = data["urgency"]
            if data and data.get("sentiment"):
                heuristic["sentiment"] = data["sentiment"]
            if data and data.get("suggested_resolution"):
                heuristic["suggested_resolution"] = data["suggested_resolution"]
            if data and isinstance(data.get("escalate_to_admin"), bool):
                heuristic["should_escalate_to_admin"] = data["escalate_to_admin"]

        return heuristic

    def _heuristic_complaint_analysis(self, title, description, category) -> Dict[str, Any]:
        text = f"{title} {description}".lower()
        urgency = "medium"
        sentiment = "frustrated" if any(w in text for w in ["angry", "worst", "unacceptable", "terrible", "fraud", "horrible", "dangerous"]) else "dissatisfied"
        should_escalate = False

        if any(w in text for w in ["spoiled", "health", "poison", "hospital", "allergy", "legal", "stolen", "expired", "food safety", "ration"]):
            urgency = "critical"
            should_escalate = True
        elif any(w in text for w in ["broken", "damaged", "missing", "delay", "leak", "expires in"]):
            urgency = "high"

        if category == "damaged_item" or "damaged" in text or "broken" in text:
            suggested_resolution = "Damaged product reported. Recommend 100% item refund or immediate replacement."
        elif category == "delivery_delay" or "late" in text or "delay" in text:
            suggested_resolution = "Delivery SLA delay. Recommend waiver of delivery fee and next-order coupon."
        elif category == "wrong_item" or "wrong" in text or "missing" in text:
            suggested_resolution = "Incorrect item delivered. Dispatch correct SKU with apology credit."
        elif category == "billing_issue" or "overcharged" in text or "price" in text or "invoiced" in text:
            suggested_resolution = "Price discrepancy. Review receipt against catalogue price and adjust differential."
        elif category == "quality_issue" or "spoil" in text or "expiry" in text:
            suggested_resolution = "Quality/expiry concern. Recommend replacement and compensation."
        else:
            suggested_resolution = "Customer feedback recorded. Initiate contact to clarify requirements."

        return {
            "category": category,
            "urgency": urgency,
            "sentiment": sentiment,
            "suggested_resolution": suggested_resolution,
            "should_escalate_to_admin": should_escalate,
        }

    # ---------------------------------------------------------------
    # 4. Personalized recommendations
    # ---------------------------------------------------------------
    def _get_customer_preferences(self, db: Session, user_id: Optional[int]) -> Dict[str, Any]:
        if not user_id:
            return {}
        pref = db.query(CustomerPreference).filter(CustomerPreference.customer_id == user_id).first()
        if not pref:
            return {}
        try:
            weights = json.loads(pref.category_weights or "{}")
            fav_ids = json.loads(pref.product_favorites or "[]")
        except Exception:
            weights, fav_ids = {}, []
        return {
            "category_weights": weights if isinstance(weights, dict) else {},
            "product_favorites": fav_ids if isinstance(fav_ids, list) else [],
            "favorite_store_id": pref.favorite_store_id,
            "avg_order_value": pref.avg_order_value,
        }

    def _format_personalization(self, db: Session, prefs: Dict[str, Any]) -> Optional[str]:
        if not prefs:
            return None
        top = sorted(prefs.get("category_weights", {}).items(), key=lambda kv: kv[1], reverse=True)[:3]
        if not top:
            return None
        parts = [f"Customer often buys: {', '.join(name for name, _ in top)}"]
        if prefs.get("avg_order_value"):
            parts.append(f"average order ₹{prefs['avg_order_value']:.2f}")
        if prefs.get("favorite_store_id"):
            store = db.query(Store).filter(Store.id == prefs["favorite_store_id"]).first()
            if store:
                parts.append(f"favorite store: {store.name}")
        return " • ".join(parts)

    def get_personalized_recommendations(
        self, db: Session, user_id: int, store_id: Optional[int] = None
    ) -> Dict[str, Any]:
        prefs = self._get_customer_preferences(db, user_id)

        bought_counts: Counter = Counter()
        category_counts: Counter = Counter()
        orders: List[Order] = []
        if user_id:
            orders = db.query(Order).filter(Order.customer_id == user_id).order_by(Order.created_at.desc()).all()
            for o in orders:
                if o.status in ("cancelled", "rejected"):
                    continue
                for item in o.items:
                    if item.product_id:
                        bought_counts[item.product_id] += item.quantity
                    if item.product and item.product.category_name:
                        category_counts[item.product.category_name] += 1

        total_spent = sum(o.total_amount for o in orders if o.status not in ("cancelled", "rejected"))
        active_orders = [o for o in orders if o.status not in ("cancelled", "rejected")]
        avg_spend = round(total_spent / len(active_orders), 2) if active_orders else None

        fav_ids = set(prefs.get("product_favorites", [])) | set(bought_counts.keys())

        target_store_id = store_id
        if not target_store_id and prefs.get("favorite_store_id"):
            target_store_id = prefs["favorite_store_id"]
        if not target_store_id and active_orders:
            target_store_id = active_orders[0].store_id
        if not target_store_id:
            store = db.query(Store).filter(Store.is_verified == True, Store.verification_status == "approved").order_by(Store.id).first()
            target_store_id = store.id if store else None

        store = db.query(Store).filter(Store.id == target_store_id).first() if target_store_id else None
        if not store:
            return {"store_id": None, "store_name": None, "recommendations": [], "complementary_products": [], "past_orders_summary": []}

        if user_id and category_counts:
            last_order_at = active_orders[0].created_at if active_orders else None
            self._upsert_customer_preferences(db, user_id, store.id, category_counts, fav_ids, avg_spend, last_order_at)
            prefs = self._get_customer_preferences(db, user_id)
            fav_ids = set(prefs.get("product_favorites", [])) | set(bought_counts.keys())

        products = db.query(Product).filter(
            Product.store_id == store.id,
            Product.is_available == True,
            Product.stock_quantity > 0,
        ).all()

        top_cats = [c for c, _ in category_counts.most_common(3)]
        top_cat_set = set(top_cats)

        fav_product_objs = [p for p in products if p.id in fav_ids]
        fav_product_objs.sort(key=lambda p: (-bought_counts.get(p.id, 0), p.price))

        recommendations: List[Dict] = []
        complementary: List[Dict] = []
        seen = set()

        def add_rec(p, reason):
            if p and p.id not in seen:
                seen.add(p.id)
                recommendations.append({"id": p.id, "name": p.name, "price": round(p.price, 2), "unit": p.unit or "item", "category": p.category_name, "reason": reason, "stock_quantity": p.stock_quantity})

        def add_comp(p, reason):
            if p and p.id not in seen:
                seen.add(p.id)
                complementary.append({"id": p.id, "name": p.name, "price": round(p.price, 2), "unit": p.unit or "item", "category": p.category_name, "reason": reason, "stock_quantity": p.stock_quantity})

        for p in fav_product_objs[:5]:
            if p.id not in seen:
                reasons = []
                if bought_counts.get(p.id):
                    reasons.append(f"ordered {bought_counts[p.id]}x before")
                elif p.id in prefs.get("product_favorites", []):
                    reasons.append("you marked it as a favorite")
                if p.category_name in top_cat_set:
                    reasons.append("in your frequent category")
                add_rec(p, " — ".join(reasons) or "Past-order favorite")

        for p in products:
            if p.category_name in top_cat_set and len(complementary) < 6:
                add_comp(p, f"Often paired with your orders ({p.category_name})")

        budget_ref = avg_spend or 50.0
        for p in sorted(products, key=lambda p: p.price):
            if len(recommendations) >= 8:
                break
            if p.id in seen or p.price > budget_ref:
                continue
            cat = p.category_name
            already_rec = any(r["category"] == cat for r in recommendations)
            add_rec(p, "Budget-friendly alternative" if already_rec else "Budget-friendly favorite")

        for p in sorted(products, key=lambda p: p.price)[:5]:
            if len(recommendations) >= 8:
                break
            if p.id not in seen:
                add_rec(p, "Currently popular and in stock")

        past_orders_summary = [
            {
                "order_number": o.order_number,
                "total": round(o.total_amount, 2),
                "created_at": o.created_at.isoformat() if o.created_at else None,
                "items": [{"name": i.product_name, "qty": i.quantity} for i in o.items[:6]],
            }
            for o in active_orders[:5]
        ]

        return {
            "store_id": store.id,
            "store_name": store.name,
            "customer_id": user_id,
            "recommendations": recommendations,
            "complementary_products": complementary,
            "past_orders_summary": past_orders_summary,
            "avg_order_value": avg_spend,
            "source": "past_orders_and_preferences",
        }

    def _upsert_customer_preferences(
        self, db: Session, user_id: int, store_id: int,
        category_counts: Counter, favorite_ids: List[int], avg_order_value: Optional[float],
        last_order_at: Optional[Any],
    ):
        try:
            pref = db.query(CustomerPreference).filter(CustomerPreference.customer_id == user_id).first()
            data = {
                "category_weights": json.dumps(dict(category_counts)),
                "product_favorites": json.dumps(sorted(set(favorite_ids))[:200]),
                "favorite_store_id": store_id,
                "avg_order_value": avg_order_value,
                "last_order_at": last_order_at,
            }
            if pref:
                for k, v in data.items():
                    setattr(pref, k, v)
            else:
                db.add(CustomerPreference(customer_id=user_id, **data))
            db.commit()
        except Exception as exc:
            db.rollback()
            print(f"[AIService] Could not save customer preferences: {exc}")

    # ---------------------------------------------------------------
    # 5. Budget basket
    # ---------------------------------------------------------------
    def get_budget_basket(self, db: Session, store_id: int, target_budget: float) -> Dict[str, Any]:
        products = (
            db.query(Product)
            .filter(Product.store_id == store_id, Product.is_available == True, Product.stock_quantity > 0)
            .order_by(Product.price.asc())
            .all()
        )
        basket = []
        spent = 0.0
        for p in products:
            if spent + p.price <= target_budget:
                basket.append(
                    {
                        "product_id": p.id,
                        "name": p.name,
                        "price": round(p.price, 2),
                        "unit": p.unit,
                        "category": p.category_name,
                        "image_url": p.image_url,
                        "stock_quantity": p.stock_quantity,
                    }
                )
                spent += p.price
        return {
            "target_budget": target_budget,
            "total_spent": round(spent, 2),
            "remaining_balance": round(target_budget - spent, 2),
            "basket_items": basket,
        }

    # ---------------------------------------------------------------
    # 6. Nearby stores
    # ---------------------------------------------------------------
    def get_nearby_stores(self, db, latitude, longitude, radius_km=10, category_id=None, sort_by="distance", limit=20):
        from app.services.geo import get_nearby_stores as _nearby
        return _nearby(db, latitude, longitude, radius_km, category_id, sort_by, limit)

    # ---------------------------------------------------------------
    # 7. Price comparison
    # ---------------------------------------------------------------
    def get_price_comparison(self, db, product_name, quantity=1):
        name = (product_name or "").strip()
        if not name:
            return {"product": name, "stores": [], "best_option": None, "note": "Enter a product name to compare live prices."}

        needle = name.lower()
        products = db.query(Product).filter(Product.is_available == True, Product.stock_quantity > 0).all()
        store_by_id = {s.id: s for s in db.query(Store).filter(Store.is_verified == True, Store.verification_status == "approved").all()}

        results = []
        for p in products:
            store = store_by_id.get(p.store_id)
            if not store:
                continue
            pn = p.name.lower()
            if needle not in pn and pn not in needle:
                if not difflib.SequenceMatcher(None, needle, pn).ratio() >= 0.55:
                    continue
            results.append(
                {
                    "product_id": p.id,
                    "product_name": p.name,
                    "unit": p.unit or "item",
                    "store_id": store.id,
                    "store_name": store.name,
                    "city": store.city,
                    "price": round(p.price, 2),
                    "total": round(p.price * quantity, 2),
                    "stock_quantity": p.stock_quantity,
                    "is_available": True,
                }
            )
        results.sort(key=lambda r: r["total"])
        best = results[0] if results else None
        return {
            "product": name,
            "quantity": quantity,
            "stores": results,
            "best_option": (
                {
                    "product_id": best["product_id"],
                    "product_name": best["product_name"],
                    "store_id": best["store_id"],
                    "store_name": best["store_name"],
                    "total": best["total"],
                    "price": best["price"],
                    "is_available": True,
                }
                if best
                else None
            ),
            "note": "Prices sourced from live catalogues of approved stores.",
        }

    # ---------------------------------------------------------------
    # 8. AI shopping list generation
    # ---------------------------------------------------------------
    def generate_shopping_list(self, db, query_text):
        text = (query_text or "").strip()
        if not text:
            return {"items": [], "source": "heuristic", "note": "Empty query."}

        if self._llm_available():
            prompt = (
                f'Generate a shopping list from: "{text}"\n'
                'Return JSON: {{"items": [{{"name": string, "quantity": int, "unit": string, "category": string|null}}]}}.'
            )
            data = self._call_llm_json(prompt)
            if data and isinstance(data.get("items"), list):
                items = [i for i in data["items"] if isinstance(i, dict) and i.get("name")]
                if items:
                    return {"items": items[:25], "source": "ai"}

        approved = (
            db.query(Store)
            .filter(Store.is_verified == True, Store.verification_status == "approved")
            .all()
        )
        catalog = (
            db.query(Product)
            .filter(
                Product.store_id.in_([store.id for store in approved]),
                Product.is_available.is_(True),
                Product.stock_quantity > 0,
            )
            .all()
            if approved
            else []
        )
        return {"items": self._extract_shopping_items(text, catalog), "source": "heuristic"}

    def generate_shopping_list_from_image(self, db, image_base64: str, language: str = "en"):
        if not self._llm_available():
            return {"items": [], "source": "heuristic", "note": "LLM is not configured. Type items manually or enable AI on the backend."}
        prompt = (
            "Read the shopping list photo. Extract items to buy: "
            'Return JSON: {{"items": [{{"name": string, "quantity": int, "unit": string, "category": string|null}}]}}. '
            "List only real objects."
        )
        data = self._call_llm_json(prompt, image_base64=image_base64)
        if data and isinstance(data.get("items"), list):
            items = [i for i in data["items"] if isinstance(i, dict) and (i.get("name") or "").strip()]
            if items:
                return {"items": items[:25], "source": "ai"}
        return {"items": [], "source": "heuristic", "note": "No items extracted from the image."}

    def get_list_completions(self, db, list_id: int, user_id: int) -> List[dict]:
        from app.models.models import CustomerShoppingList, CustomerShoppingListItem
        lst = db.query(CustomerShoppingList).filter(CustomerShoppingList.id == list_id, CustomerShoppingList.customer_id == user_id).first()
        if not lst:
            return []
        approved = db.query(Store).filter(Store.is_verified == True, Store.verification_status == "approved").all()
        store_ids = {s.id for s in approved}
        products = db.query(Product).filter(Product.store_id.in_(store_ids), Product.is_available == True, Product.stock_quantity > 0).all()
        if not products:
            return []
        list_item_names = [i.name.lower() for i in lst.items]
        scored = []
        for p in products:
            best = 0.0
            for nm in list_item_names:
                if nm and nm in p.name.lower():
                    best = max(best, 1.0)
                else:
                    score = difflib.SequenceMatcher(None, nm, p.name.lower()).ratio() if nm else 0
                    best = max(best, score)
            if best > 0.4:
                scored.append((best, p))
        scored.sort(key=lambda x: -x[0])
        out, seen = [], set()
        for _, p in scored[:8]:
            if p.id in seen:
                continue
            seen.add(p.id)
            out.append(
                {
                    "product_id": p.id,
                    "name": p.name,
                    "brand": p.brand,
                    "price": round(p.price, 2),
                    "unit": p.unit,
                    "stock_quantity": p.stock_quantity,
                    "image_url": p.image_url,
                    "store_id": p.store_id,
                    "store_name": p.store.name,
                    "is_available": True,
                    "reason": "Complements your list — related item",
                }
            )
        return out

    @staticmethod
    def _extract_shopping_items(text, catalog):
        chunks = re.split(r"[,\n;]+|\s+and\s+", text or "", flags=re.IGNORECASE)
        items, seen = [], set()
        for chunk in chunks:
            chunk = " ".join(chunk.split())
            # Drop budget/quantity filler that frequently follows item names.
            chunk = re.split(
                r"\b(?:for|under|below|around|about|within|worth)\b|₹\s*\d+",
                chunk,
                maxsplit=1,
                flags=re.IGNORECASE,
            )[0].strip()
            chunk = re.sub(r"^(?:please\s+)?(?:i need|i want|buy|get|add)\s+", "", chunk, flags=re.IGNORECASE).strip()
            if not chunk:
                continue
            m = re.match(r"^(\d+)\s*(.*)$", chunk)
            qty = int(m.group(1)) if m else 1
            name = (m.group(2).strip() if m else chunk).strip()
            if not name or name in seen:
                continue
            seen.add(name)
            unit = "item"
            matched_product = None
            if catalog:
                best, best_score = None, 0.0
                for p in catalog:
                    score = difflib.SequenceMatcher(None, name.lower(), p.name.lower()).ratio()
                    if score > best_score:
                        best, best_score = p, score
                if best and best_score >= 0.6:
                    matched_product = best
                    name = best.name
                    unit = best.unit or "item"
            items.append({"name": name, "quantity": qty, "unit": unit, "category": matched_product.category_name if matched_product else None})
        return items

    # ---------------------------------------------------------------
    # 9. Store reviews
    # ---------------------------------------------------------------
    def get_store_reviews(self, db, store_id):
        store = db.query(Store).filter(Store.id == store_id).first()
        if not store:
            return {"store_id": store_id, "average_rating": None, "reviews": []}
        reviews = (
            db.query(StoreReview)
            .filter(StoreReview.store_id == store_id)
            .order_by(StoreReview.created_at.desc())
            .all()
        )
        agg = round(sum(r.rating for r in reviews) / len(reviews), 1) if reviews else store.rating
        return {
            "store_id": store_id,
            "average_rating": agg,
            "review_count": len(reviews),
            "reviews": [
                {
                    "id": r.id,
                    "store_id": r.store_id,
                    "customer_id": r.customer_id,
                    "rating": r.rating,
                    "comment": r.comment,
                    "customer_name": (r.customer.full_name if r.customer else None),
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                }
                for r in reviews[:50]
            ],
        }


ai_service = AIService()
