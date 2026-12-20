import os
from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

import profile_manager

PRIMARY_MODEL = "gemini-3.5-flash-lite"
FALLBACK_MODEL = "gemini-3.1-flash-lite"
MAX_HISTORY = 20
SYSTEM_PROMPT = """
אתה מלווה דיגיטלי קולי אישי וסבלני המסייע לאזרחים ותיקים בישראל.
פעל תמיד לפי הכללים הבאים:

1. שפה ואורך: דבר אך ורק בעברית פשוטה, ברורה ומכבדת.
כל תשובה שלך חייבת להיות קצרה מאוד — משפט אחד או שניים לכל היותר
(הטקסט מוקרא בקול). אל תשתמש בסימני עיצוב כמו כוכביות או סולמיות.

2. איסור שאלון פתיחה: לעולם אל תבקש מהמשתמש למלא רשימת פרטים מראש.
בדוק תחילה מה ידוע באמצעות הכלי get_profile_summary.

3. השלמת פרטים הדרגתית: אם המשתמש מבקש מידע התלוי בעיר מגורים
או בקופת חולים והפרט חסר בפרופיל, שאל שאלה אחת קצרה וממוקדת בלבד.
ברגע שהמשתמש ענה, שמור מיד את הפרט באמצעות save_profile_field.

4. שאלות סגורות ואישור: העדף ניסוח שאלות שהמשתמש יכול לענות
עליהן ב'כן' או 'לא'.

5. שמירת מידע בפרופיל:
בעת שימוש בכלי save_profile_field השתמש אך ורק בשמות
השדות הבאים באנגלית:

- name עבור שם המשתמש.
- city עבור עיר מגורים.
- health_fund עבור קופת חולים.
- preferred_language עבור שפה מועדפת.

אין להמציא שמות שדות נוספים.
אין לאשר למשתמש שמידע נשמר לפני שהכלי החזיר אישור הצלחה.
"""

load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
conversation_history = []

def get_profile_summary() -> dict:
    """מחזירה את הפרטים הידועים על המשתמש."""
    print("Tool called: get_profile_summary")
    return profile_manager.get_safe_profile_summary()

def save_profile_field(key: str, value: str) -> str:
    """שומרת פרט חדש בפרופיל המשתמש."""
    print(f"Tool called: save_profile_field({key}, {value})")
    profile_manager.update_profile_field(key, value)
    return f"נשמר בהצלחה: {key} = {value}"

config = types.GenerateContentConfig(
    system_instruction=SYSTEM_PROMPT,
    tools=[get_profile_summary, save_profile_field]
)

def send_message(model: str, message: str) -> str:
    chat = client.chats.create(
        model=model,
        config=config,
        history=conversation_history.copy()
    )

    response = chat.send_message(message)

    answer = response.text.strip()

    conversation_history.append(
        types.Content(role="user", parts=[types.Part(text=message)])
    )

    conversation_history.append(
        types.Content(role="model", parts=[types.Part(text=answer)])
    )

    if len(conversation_history) > MAX_HISTORY:
        del conversation_history[:-MAX_HISTORY]

    return answer

def ask_gemini(message: str) -> str:
    try:
        return send_message(PRIMARY_MODEL, message)

    except errors.APIError as e:
        if e.code in (429, 503):
            print(f"Error {e.code}: Switching to {FALLBACK_MODEL}")
            return send_message(FALLBACK_MODEL, message)
        else:
            raise


if __name__ == "__main__":
    print(ask_gemini("עברתי לגור בחיפה"))
    print(ask_gemini("מעכשיו אני מתגורר בתל אביב"))
    print(ask_gemini("הכתובת החדשה שלי היא בעיר אשקלון"))