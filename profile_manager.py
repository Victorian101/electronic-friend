import json                 # ייבוא הספרייה כדי לאפשר יצירה קלה של קבצי json מקבצי py
from pathlib import Path    # יבוא המחלקה Path מהספרייה pathlib לעבודה נוחה עם נתיבי קבצים


PROFILE_PATH = Path(__file__).resolve().with_name("user_profile.json")
# יצירת משתנה שישמור את הנתיב שמוביל לקובץ json
# string וסוגו הוא (profile_manager) מכיל את הנתיב לקובץ הנוכחי __file__
# בעזרת Path נוצר אובייקט שמאפשר לעבוד עם הנתיב
# המתודה ()resolve. מהמחלקה Path מנרמלת את הנתיב לנתיב של קובץ במחשב (ולא של התוכנה - IDE) למחלקה הנוכחית
# הפונקציה with_name מחליפה את השם האחרון מהנתיב (שכרגע מצביע למחלקה הנוכחית) בקובץ הרצוי (שהוא ה-json)

PUBLIC_FIELDS = {
    "name",
    "city",
    "health_fund",
    "preferred_language"
}

SENSITIVE_FIELDS = {
    "id_number",
    "phone"
}

def load_profile() -> dict:         # הגדרת פונקציה load_profile עם רמז לערך החזרה (מיוצג ע"י החץ) מסוג dict
    """
    Load the user profile from the local JSON file.
    If the file does not exist, create it with default profile data.

    Returns:
        dict: The loaded or newly created user profile.
    """
    if not PROFILE_PATH.exists():   # בדיקה האם הנתיב במשתנה PROFILE_PATH שיצרנו קודם, אכן קיים. התנאי יתקיים אם לא
        default_profile = {         # אם התנאי התקיים ואין נתיב חוקי, נוצר משתנה זמני מסוג dict שבהמשך יישמר בקובץ json
            "PUBLIC_FIELDS": {
                "preferred_language": "עברית"
            },
            "SENSITIVE_FIELDS": {}       
        }

        with open(PROFILE_PATH, "w", encoding="utf-8") as file:
            # המילה with משמשת לניהול משאבים באופן אוטומטי. במקרה הזה אנחנו מכוונים לקובץ ה-json
            # המילה open תפתח את הקובץ שנמצא בנתיב PROFILE_PATH. אם הקובץ לא קיים הוא יווצר, ואם קיים תוכנו יימחק. במקרה שלנו אם הגענו לכאן, הוא לא קיים
            # הגדרת הקובץ במצב כתיבה ע"י "w"
            # הגדרת קידוד התווים לכתיבה בכל שפה (encoding="utf-8")
            # החלק as file אומר שאחרי שהאובייקט שמייצג את הקובץ נבנה, הוא נשמר במשתנה בשם file

            json.dump(default_profile, file,            # הפונקציה json.dump ממירה אובייקט פייתון לקובץ json. בשבילה ייבאנו את json
                      ensure_ascii=False, indent=2)
            # הארגומנטים הם:
            # ה-dict מתחילת הפונקציה שאותו נרצה להכניס ל-json
            # הנתיב של הקובץ שאליו נרצה לכתוב את המידע
            # מאפשר שמירה של תווים בצורת המקורית גם אם אינם חלק מטבלת ASCII
            # יצירת הזחה בין רמות קינון בקובץ ה-json כדי שיהיה יותר ברור וקל לקריאה (במקרה שלנו 2 רווחים)

        return default_profile

    with open(PROFILE_PATH, "r", encoding="utf-8") as file: # במקרה שהקובץ כן קיים, נעבור לכאן לקריאה של הקובץ במקום ליצור אותו
        return json.load(file)


def get_safe_profile_summary() -> dict:     # הגדרת פונקציה להחזרת שדות שמותר לעביר למודל השפה בלבד, מקובץ ה-json
    profile = load_profile()                # משתנה ששומר את הפרופיל ממנו מקבלים את המידע על השדות הפומביים והפרטיים
    safe_profile = {}                       # המילון שיחזיק ויחזיר רק את המידע מהשדות הפומביים

    for key, value in profile.get("PUBLIC_FIELDS", {}).items(): # לולאה העוברת על כל אחד מזוגות המידע שנמצאים ב-PUBLIC_FIELDS
        safe_profile[key] = value                               # ומכניסה אותם למשתנה הזמני safe_profile

    for key in profile.get("SENSITIVE_FIELDS", {}): # לולאה העוברת על המידע ששמור במשתנה profile שהתקבל מקובץ ה-json ומקוטלג בשדות החסויים
        safe_profile[key] = "שמור מקומית"           # לכל מפתח מהשדות החסויים מתווסף ברירת מחדל "שמור מקומית" כדי לא לחשוף מידע רגיש

    return safe_profile


def update_profile_field(key: str, value: str) -> dict:
    """
    Add or update a field in the user profile and save
    the updated profile to the local JSON file.

    Args:
        key (str): The name of the profile field.
        value (str): The new value of the field.

    Returns:
        dict: The complete updated profile for local UI use only.
    """
    profile = load_profile()        # משתנה ששומר את הפרופיל ממנו מקבלים את המידע על השדות הפומביים והפרטיים

#    if "PUBLIC_FIELDS" not in profile:
 #       profile["PUBLIC_FIELDS"] = {}

  #  profile["PUBLIC_FIELDS"][key] = value

    if key in PUBLIC_FIELDS:
        profile["PUBLIC_FIELDS"][key] = value

    elif key in SENSITIVE_FIELDS:
        profile["SENSITIVE_FIELDS"][key] = value

    else:
        raise ValueError("שדה לא מורשה לשמירה")    
    
    with open(PROFILE_PATH, "w", encoding="utf-8") as file: #החלק הזה נמצא בפונקציה load_profile, הסבר עליו נמצא שם
        json.dump(profile, file,
                  ensure_ascii=False, indent=2)

    return profile          # מחזירה את המידע של הפרופיל, בעתיד זה ישמש כדי להציג למשתמש את המידע העדכני עליו בממשק משתמש