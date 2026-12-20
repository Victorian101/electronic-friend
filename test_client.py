import asyncio
import websockets

async def test():
    async with websockets.connect("ws://127.0.0.1:8000/ws") as ws:
        while True:
            message = input("אתה: ")

            if message == "exit":
                break

            await ws.send(message)
            print("Gemini:", await ws.recv())

asyncio.run(test())