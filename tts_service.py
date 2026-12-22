import base64
import io
import edge_tts

# base64 - ספרייה לקידוד נתונים בינאריים למחרוזת טקסט
# io - ספרייה המאפשרת עבודה עם נתונים בזיכרון המחשב
# edge_tts - ספרייה לתקשורת עם שירות ההקראה של Microsoft

# הגדרת הקול הנשי בעברית שישמש להקראת התשובות
# חלופה לקול גברי: he-IL-AvriNeural
VOICE_NAME = "he-IL-HilaNeural"


# async def - הגדרת פונקציה אסינכרונית, המאפשרת
# להמתין לפעולות רשת מבלי לחסום את כל פעילות השרת.
#
# text: str - רמז לסוג הפרמטר שהפונקציה מקבלת (מחרוזת).
# -> str - רמז לסוג הערך שהפונקציה מחזירה (מחרוזת).

async def text_to_base64_mp3(text: str) -> str:
    """
    Convert text to Hebrew speech in MP3 format
    and return the audio encoded as a Base64 string.

    Args:
        text (str): The text to convert to speech.

    Returns:
        str: The MP3 audio encoded as a Base64 string.
    """

    # יצירת אובייקט לתקשורת עם שירות ההקראה
    # באמצעות הטקסט שהתקבל והקול שהוגדר.
    communicate = edge_tts.Communicate(text, VOICE_NAME)

    # io.BytesIO() - יצירת מאגר זמני של נתונים בינאריים
    # בזיכרון המחשב, שבו נשמור את נתוני השמע.
    # כך אין צורך ליצור קובץ MP3 פיזי במחשב
    # עבור כל תשובה של הסוכן.
    audio_stream = io.BytesIO()

    # async for - לולאה אסינכרונית שמקבלת את נתוני
    # השמע בחלקים (chunks) משירות ההקראה,
    # מבלי לחסום את פעילות השרת בזמן ההמתנה.
    async for chunk in communicate.stream():

        # סינון הנתונים המתקבלים משירות ההקראה,
        # כך שיישמרו רק חלקים המכילים נתוני שמע.
        if chunk["type"] == "audio":

            # הוספת נתוני השמע למאגר הזמני בזיכרון.
            audio_stream.write(chunk["data"])

    # getvalue() - שליפת כל נתוני השמע שנאספו בזיכרון.
    #
    # Base64 - שיטת קידוד המאפשרת לייצג מידע בינארי,
    # כמו שמע, באמצעות מחרוזת טקסט שניתן להעביר ב-JSON.
    # חשוב: מדובר בקידוד ולא בהצפנה.
    #
    # b64encode() - המרת הנתונים הבינאריים לקידוד Base64.
    # decode("utf-8") - המרת התוצאה למחרוזת טקסט מסוג str.
    #
    # החזרת המחרוזת לשרת לצורך העברתה לממשק המשתמש.
    return base64.b64encode(
        audio_stream.getvalue()
    ).decode("utf-8")