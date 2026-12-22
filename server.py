
"""
FastAPI WebSocket server for the Electronic Friend project.

This module connects the web interface, the Gemini agent,
the local user profile and the text-to-speech service.
"""

import sys
import asyncio

# הגדרת מנגנון ניהול הפעולות האסינכרוניות במערכת Windows.
# ההגדרה מתבצעת לפני ייבוא רכיבי השרת ושירות הקול.
if sys.platform == "win32":
    asyncio.set_event_loop_policy(
        asyncio.WindowsProactorEventLoopPolicy()
    )

import json
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

import uvicorn

# ייבוא הרכיבים הפנימיים של הפרויקט.
import agent_core
import profile_manager
from tts_service import text_to_base64_mp3


# --------------------------------------------------
# Server initialization - אתחול השרת
# --------------------------------------------------

# קבלת הנתיב לתיקייה שבה נמצא הקובץ הנוכחי.
# שימוש בנתיב מוחלט מאפשר לאתר את קובצי הממשק
# גם כאשר השרת מופעל מתיקיית עבודה אחרת.
BASE_DIR = Path(__file__).resolve().parent

# הגדרת הנתיב לתיקיית ממשק המשתמש.
STATIC_DIR = BASE_DIR / "static"

# יצירת אפליקציית FastAPI בכל מערכות ההפעלה.
app = FastAPI()

# חיבור תיקיית הקבצים הסטטיים לשרת.
app.mount(
    "/static",
    StaticFiles(directory=STATIC_DIR),
    name="static"
)

# מנעול אסינכרוני המונע ממספר בקשות להפעיל
# את הסוכן במקביל ולשנות את היסטוריית השיחה
# או את קובץ הפרופיל באותו הזמן.
agent_lock = asyncio.Lock()

# הגבלת זמן הפקת השמע בשניות.
# אם שירות הקול מתעכב, עדיין תישלח תשובה כתובה.
TTS_TIMEOUT = 20


# --------------------------------------------------
# Profile management - ניהול תצוגת הפרופיל
# --------------------------------------------------

def get_ui_profile() -> dict:
    """
    Return only authorized public profile fields
    for display in the web interface.

    Returns:
        dict: A filtered user profile.
    """

    # קבלת הגרסה המסוננת של הפרופיל ממנהל הפרופיל.
    profile = profile_manager.get_safe_profile_summary()

    # סינון נוסף בצד השרת:
    # רק שדות ציבוריים מורשים יישלחו לדפדפן.
    # כך לא מסתמכים רק על הסתרת שדות בממשק המשתמש.
    return {
        key: value
        for key, value in profile.items()
        if key in profile_manager.PUBLIC_FIELDS
        and key not in profile_manager.SENSITIVE_FIELDS
        and isinstance(value, str)
        and value not in ("SAVED_LOCALLY", "שמור מקומית")
    }


# --------------------------------------------------
# Error handling - טיפול בשגיאות
# --------------------------------------------------

async def send_error(ws: WebSocket, message: str) -> None:
    """
    Send a user-friendly error message to the web client.

    Args:
        ws: The active WebSocket connection.
        message: The error message to display.
    """

    # מבנה ההודעה תואם לסוג error
    # שכבר נתמך בקובץ index.html.
    await ws.send_json({
        "type": "error",
        "text": message
    })


# --------------------------------------------------
# Text-to-speech - המרת טקסט לקול
# --------------------------------------------------

async def generate_audio(text: str) -> str | None:
    """
    Convert text into Base64-encoded MP3 audio.

    If audio generation fails or times out,
    return None so the text response can still be sent.

    Args:
        text: The agent's textual response.

    Returns:
        str | None: Base64 audio or None on failure.
    """

    try:
        # הפעלת שירות הקול עם הגבלת זמן המתנה.
        audio = await asyncio.wait_for(
            text_to_base64_mp3(text),
            timeout=TTS_TIMEOUT
        )

        # אם לא התקבל שמע, נחזיר None.
        return audio or None

    except TimeoutError:
        # שירות הקול לא סיים בזמן שהוגדר.
        print("TTS generation timed out")
        return None

    except Exception as error:
        # במקרה של תקלה בשירות הקול,
        # המערכת תמשיך לפעול באמצעות טקסט בלבד.
        # נדפיס רק את סוג השגיאה ללא מידע אישי.
        print(f"TTS error: {type(error).__name__}")
        return None


# --------------------------------------------------
# HTTP endpoint - טעינת ממשק המשתמש
# --------------------------------------------------

@app.get("/")
async def index() -> FileResponse:
    """
    Serve the main HTML page of the application.

    Returns:
        FileResponse: The main web interface.
    """

    # כאשר המשתמש נכנס לכתובת השרת בדפדפן,
    # השרת מחזיר את קובץ ה-HTML הראשי.
    return FileResponse(STATIC_DIR / "index.html")


# --------------------------------------------------
# WebSocket endpoint - ניהול השיחה עם המשתמש
# --------------------------------------------------

@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket) -> None:
    """
    Manage the WebSocket connection with the web client.

    Send the initial profile, receive user messages,
    communicate with the Gemini agent, generate audio
    and return responses with the updated profile.

    Args:
        ws: The WebSocket connection.
    """

    # אישור בקשת ההתחברות מהדפדפן.
    await ws.accept()

    print("Client connected")

    try:

        # ------------------------------------------
        # שלב 1: שליחת הפרופיל ההתחלתי לממשק
        # ------------------------------------------

        try:
            async with agent_lock:
                profile = get_ui_profile()

            await ws.send_json({
                "type": "profile_update",
                "profile": profile
            })

        except WebSocketDisconnect:
            raise

        except Exception as error:
            print(f"Profile error: {type(error).__name__}")

            await send_error(
                ws,
                "לא ניתן לטעון כרגע את הפרופיל שלך."
            )

        # ------------------------------------------
        # שלב 2: קבלת הודעות מהמשתמש בלולאה
        # ------------------------------------------

        while True:

            try:
                # המתנה לקבלת הודעה בפורמט JSON.
                # ההודעה יכולה להגיע מהמיקרופון,
                # מהקלדת טקסט או מכפתורי כן ולא.
                data = await ws.receive_json()

            except (ValueError, KeyError, TypeError):
                # טיפול בהודעה שאינה בפורמט תקין.
                await send_error(
                    ws,
                    "ההודעה לא התקבלה כראוי. אנא נסו שוב."
                )
                continue

            # בדיקה שהמידע שהתקבל הוא מילון.
            if not isinstance(data, dict):
                await send_error(
                    ws,
                    "התקבלה הודעה לא תקינה."
                )
                continue

            # בדיקה שסוג ההודעה תואם לממשק המשתמש.
            if data.get("type") != "user_message":
                await send_error(
                    ws,
                    "סוג ההודעה אינו נתמך."
                )
                continue

            # שליפת תוכן ההודעה.
            message = data.get("text")

            # בדיקה שההודעה מכילה טקסט.
            if not isinstance(message, str):
                await send_error(
                    ws,
                    "אנא הזינו הודעת טקסט תקינה."
                )
                continue

            # הסרת רווחים מיותרים מתחילת וסוף ההודעה.
            message = message.strip()

            # מניעת שליחת הודעה ריקה למודל השפה.
            if not message:
                await send_error(
                    ws,
                    "לא התקבלה הודעה. אנא נסו שוב."
                )
                continue

            # --------------------------------------
            # שלב 3: העברת ההודעה לסוכן Gemini
            # --------------------------------------

            try:

                # המנעול מבטיח שרק בקשה אחת בכל רגע
                # תפעיל את הסוכן ותעדכן את הפרופיל.
                async with agent_lock:

                    # ask_gemini היא פונקציה סינכרונית.
                    # הפעלתה ב-Thread נפרד מונעת חסימה
                    # של מנגנון התקשורת האסינכרוני.
                    answer = await asyncio.to_thread(
                        agent_core.ask_gemini,
                        message
                    )

                    # בדיקה שהמודל החזיר תשובה תקינה.
                    if not isinstance(answer, str):
                        raise ValueError("Invalid agent response")

                    answer = answer.strip()

                    if not answer:
                        raise ValueError("Empty agent response")

                    # קבלת הפרופיל לאחר הטיפול בהודעה,
                    # מכיוון שהסוכן עשוי לשמור פרט חדש.
                    try:
                        profile = get_ui_profile()

                    except Exception as error:
                        print(
                            f"Profile error: "
                            f"{type(error).__name__}"
                        )

                        # לא נמחק את הפרופיל הקיים בממשק
                        # במקרה של כשל זמני בקריאתו.
                        profile = None

            except Exception as error:

                # מנגנון המעבר למודל גיבוי כבר נמצא
                # בקובץ agent_core.py.
                # לכאן נגיע אם הסוכן לא הצליח לספק תשובה.
                #כך נוכל לראות את קוד השגיאה ואת הסטטוס שלה בלי להדפיס את תוכן השיחה.
                print(f"Agent error: {type(error).__name__}")
                print(f"Error code: {getattr(error, 'code', 'Unknown')}")
                print(f"Error status: {getattr(error, 'status', 'Unknown')}")

                await send_error(
                    ws,
                    "יש כרגע בעיה בקבלת התשובה. "
                    "אנא נסו שוב."
                )

                # חזרה לתחילת הלולאה ללא סגירת החיבור.
                continue

            # --------------------------------------
            # שלב 4: המרת התשובה לשמע
            # --------------------------------------

            audio = await generate_audio(answer)

            # --------------------------------------
            # שלב 5: שליחת התשובה לממשק המשתמש
            # --------------------------------------

            # שליחת התשובה הטקסטואלית, השמע
            # והפרופיל המעודכן בהודעת JSON אחת.
            await ws.send_json({
                "type": "agent_response",
                "text": answer,
                "audio": audio,
                "profile": profile
            })

    except WebSocketDisconnect:

        # טיפול בהתנתקות רגילה של המשתמש,
        # למשל בעת סגירת הדפדפן.
        print("Client disconnected")

    except Exception as error:

        # טיפול בשגיאה בלתי צפויה בחיבור.
        # אין להדפיס תוכן הודעות או פרטים אישיים.
        print(f"WebSocket error: {type(error).__name__}")

        # סגירת החיבור במקרה של תקלה בלתי צפויה.
        try:
            await ws.close(code=1011)

        except Exception:
            # ייתכן שהחיבור כבר נסגר.
            pass


# --------------------------------------------------
# Server startup - הפעלת השרת
# --------------------------------------------------

# התנאי מבטיח שהשרת יופעל רק כאשר מריצים
# את הקובץ ישירות ולא כאשר מייבאים אותו.
if __name__ == "__main__":

    # הפעלת השרת המקומי בפורט 8000.
    # ללא reload, בהתאם לדרישות הפרויקט.
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=8000
    )
