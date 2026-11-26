
import asyncio
import socket
import websockets

UDP_HOST = "127.0.0.1"
UDP_PORT = 5055

WS_HOST = "127.0.0.1"
WS_PORT = 8765

clients = set()


async def browser_handler(websocket):
    clients.add(websocket)
    print("[BRIDGE] Browser connected")

    try:
        await websocket.wait_closed()
    finally:
        clients.discard(websocket)
        print("[BRIDGE] Browser disconnected")


async def forward_udp():
    loop = asyncio.get_running_loop()

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind((UDP_HOST, UDP_PORT))
    sock.setblocking(False)

    print(f"[BRIDGE] UDP listening on {UDP_PORT}")

    while True:
        data, _ = await loop.sock_recvfrom(sock, 1024)

        message = data.decode("utf-8", errors="ignore").strip()

        if not (message.startswith("BPM,") or message.startswith("BEAT,")):
            continue

        if clients:
            await asyncio.gather(
                *[
                    client.send(message)
                    for client in tuple(clients)
                ],
                return_exceptions=True
            )


async def main():
    async with websockets.serve(
        browser_handler,
        WS_HOST,
        WS_PORT
    ):
        print(f"[BRIDGE] WebSocket running on {WS_PORT}")
        await forward_udp()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("[BRIDGE] Stopped")
