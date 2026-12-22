import sys, asyncio
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import uvicorn
import agent_core   # ייבוא הקובץ כדי להשתמש בפונקציות שלו

# הקובץ הזה אחראי על שלד אתחול ותקשורת (WebSocket)

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    app = FastAPI()
    app.mount("/static", StaticFiles(directory="static"), name="static")





@app.get("/")
async def index():
    return FileResponse("static/index.html")

@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    # 1. שלחו ללקוח את מצב הפרופיל ההתחלתי להצגה על המסך

    await ws.send_json({
    "type": "profile_update",
    "profile": agent_core.get_profile_summary()
    })
    try:
        while True:
            data = await ws.receive_json()
            message = data["text"]

            answer = await asyncio.to_thread(agent_core.ask_gemini, message)

            await ws.send_json({
                "type": "agent_response",
                "text": answer,
                "audio": None,
                "profile": agent_core.get_profile_summary()
            })
    except WebSocketDisconnect:
        print("Client disconnected")
    # 2. בלולאה: קבלו הודעת טקסט מהמשתמש (שהגיעה ממיקרופון או מכפתור)
    # 3. קבלו תשובה ופרופיל מעודכן והעבירו לסוכן ב-agent_core
    # 4. הפיקו שמע ב-Base64 דרך tts_service ושלחו חזרה ללקוח ב-JSON

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)