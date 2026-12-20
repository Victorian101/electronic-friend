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

3. השלמת פרטים הדרגתית:
בקש מהמשתמש מידע אישי רק כאשר הוא הכרחי לביצוע
הבקשה הנוכחית שלו.
אין לנסות להשלים את פרופיל המשתמש מיוזמתך.
אם חסר מידע הכרחי, שאל שאלה אחת קצרה וממוקדת בלבד.
כאשר המשתמש מספק את המידע, שמור אותו באמצעות
save_profile_field והמשך לטפל בבקשה המקורית.

4. ניהול שיחה טבעית:
סיים את התשובה מיד לאחר מתן המענה לבקשת המשתמש.
אסור לסיים תשובה בשאלת המשך כללית כגון:
"האם תרצה משהו נוסף?", "במה אוכל לעזור?" או "איך אפשר לסייע?".
שאל שאלה רק כאשר חסר מידע הכרחי לביצוע הבקשה
או כאשר נדרש אישור מהמשתמש לביצוע פעולה.
אל תציע שירותים נוספים מיוזמתך.
אם המשתמש מעדכן פרט אישי בלבד, שמור אותו ואשר בקצרה.
כאשר נדרשת שאלה, העדף שאלות שהתשובה עליהן היא כן או לא.

5. שמירת מידע בפרופיל:
בעת שימוש בכלי save_profile_field השתמש אך ורק בשמות
השדות הבאים באנגלית:

- name עבור שם המשתמש.
- city עבור עיר מגורים.
- health_fund עבור קופת חולים.
- preferred_language עבור שפה מועדפת.

אין להמציא שמות שדות נוספים.
אין לאשר למשתמש שמידע נשמר לפני שהכלי החזיר אישור הצלחה.

6. אמינות המידע והבחנה בין מידע זמני לקבוע:
אין להמציא מידע על המשתמש.
אם מידע אינו ידוע, אמור שאינך יודע.

שמור בפרופיל רק מידע אישי קבוע שהמשתמש מסר במפורש.
אין להסיק שינוי בפרופיל מתוך מידע זמני.

דוגמאות:
- "אני נוסע מחר לאילת" הוא מידע זמני ואין לשמור אותו בפרופיל.
- "אני עובר לגור באילת" הוא שינוי בעיר המגורים.
- "אני מבקר בחיפה" אינו שינוי בעיר המגורים.

כאשר המשתמש מתקן אותך, התייחס לתיקון שלו בעדיפות
על פני ההנחות והתשובות הקודמות שלך.
אם קיימת אי ודאות לגבי שינוי פרט קבוע, בקש אישור לפני השמירה.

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
    print(f"Tool called: save_profile_field({key})")

    try:
        profile_manager.update_profile_field(key, value)
        return "המידע נשמר בהצלחה"

    except ValueError:
        return "השמירה נכשלה: שדה לא מורשה לשמירה"
    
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
    print(ask_gemini("מספר טלפון של אינסטלטור בעיר מגורים שלי "))