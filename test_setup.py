import asyncio, os
from dotenv import load_dotenv
from google import genai
import edge_tts

load_dotenv()

async def verify():
    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
    res = client.models.generate_content(
    model="gemini-3.5-flash-lite",
    contents="ענה במשפט אחד, האם החיבור ל api של gimini עוד כמו שצריך?"
    )
    print("Gemini Response: ", res.text.strip())

    communicate = edge_tts.Communicate("שלום אני דניאלה גידברג", "he-IL-HilaNeural")
    await communicate.save("test_voice.mp3")
    print("Audio file generated: test_voice_mp3")

if __name__ == "__main__":
    asyncio.run(verify())