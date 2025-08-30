import os
import uuid
from datetime import datetime, timedelta
from typing import Optional
import aiohttp
import jwt

class VideoService:
    def __init__(self):
        self.api_key = os.getenv("JITSI_API_KEY", "your-jitsi-api-key")
        self.app_id = os.getenv("JITSI_APP_ID", "your-jitsi-app-id")
        self.base_url = os.getenv("JITSI_BASE_URL", "https://8x8.vc")
        
    async def create_meeting_room(self, room_id: str, scheduled_time: datetime) -> str:
        """Create a secure video meeting room"""
        
        # Generate JWT token for secure room access
        payload = {
            "iss": self.app_id,
            "aud": "jitsi",
            "exp": int((scheduled_time + timedelta(hours=2)).timestamp()),
            "nbf": int((scheduled_time - timedelta(minutes=15)).timestamp()),
            "sub": self.api_key,
            "room": room_id,
            "context": {
                "user": {
                    "moderator": "true",
                    "name": "BeSafe Therapy Session"
                },
                "features": {
                    "livestreaming": "false",
                    "recording": "true",
                    "transcription": "false"
                }
            }
        }
        
        # Sign the JWT token
        token = jwt.encode(payload, self.api_key, algorithm="HS256")
        
        # Create meeting URL
        meeting_url = f"{self.base_url}/{room_id}?jwt={token}"
        
        return meeting_url
    
    async def get_room_info(self, room_id: str) -> dict:
        """Get information about a meeting room"""
        try:
            async with aiohttp.ClientSession() as session:
                headers = {
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json"
                }
                
                async with session.get(
                    f"{self.base_url}/api/rooms/{room_id}",
                    headers=headers
                ) as response:
                    if response.status == 200:
                        return await response.json()
                    return {"error": "Room not found"}
        except Exception as e:
            return {"error": str(e)}
    
    async def end_meeting(self, room_id: str) -> bool:
        """End a meeting room"""
        try:
            async with aiohttp.ClientSession() as session:
                headers = {
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json"
                }
                
                async with session.delete(
                    f"{self.base_url}/api/rooms/{room_id}",
                    headers=headers
                ) as response:
                    return response.status == 200
        except Exception:
            return False

# Initialize service
video_service = VideoService()

async def create_meeting_room(room_id: str, scheduled_time: datetime) -> str:
    """Create a meeting room for therapy sessions"""
    return await video_service.create_meeting_room(room_id, scheduled_time)

async def get_meeting_info(room_id: str) -> dict:
    """Get meeting room information"""
    return await video_service.get_room_info(room_id)

async def end_meeting(room_id: str) -> bool:
    """End a meeting room"""
    return await video_service.end_meeting(room_id)
