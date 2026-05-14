from __future__ import annotations

from json import JSONDecodeError

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.modules.realtime.manager import realtime_manager

router = APIRouter()


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    connection_id = await realtime_manager.connect(websocket)
    await websocket.send_json({"type": "connected"})

    try:
        while True:
            try:
                message = await websocket.receive_json()
            except JSONDecodeError:
                await websocket.send_json(
                    {
                        "type": "system.error",
                        "error": {"code": "INVALID_JSON", "message": "Message must be valid JSON"},
                    }
                )
                continue

            if not isinstance(message, dict):
                await websocket.send_json(
                    {
                        "type": "system.error",
                        "error": {"code": "INVALID_MESSAGE_FORMAT", "message": "Message must be a JSON object"},
                    }
                )
                continue

            message_type = message.get("type")

            if message_type == "subscribe":
                channels = message.get("channels", [])
                if not isinstance(channels, list):
                    await websocket.send_json(
                        {
                            "type": "system.error",
                            "error": {"code": "INVALID_SUBSCRIBE", "message": "channels must be a list"},
                        }
                    )
                    continue

                subscribed = await realtime_manager.subscribe(connection_id, channels)
                await websocket.send_json(
                    {"type": "subscribed", "channels": subscribed}
                )
            elif message_type == "ping":
                await realtime_manager.mark_alive(connection_id)
                await realtime_manager.cleanup_stale_connections()
                await websocket.send_json({"type": "pong"})
            else:
                await websocket.send_json(
                    {
                        "type": "system.error",
                        "error": {"code": "UNKNOWN_MESSAGE_TYPE", "message": "Unsupported message type"},
                    }
                )
    except WebSocketDisconnect:
        pass
    finally:
        await realtime_manager.disconnect(connection_id)
