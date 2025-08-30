import os
import base64
import json
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
import aiohttp
import asyncio
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build

class ZoomService:
    def __init__(self):
        self.api_key = os.getenv("ZOOM_API_KEY")
        self.api_secret = os.getenv("ZOOM_API_SECRET")
        self.base_url = "https://api.zoom.us/v2"
        
    async def create_meeting(self, therapist_email: str, client_name: str, scheduled_time: datetime, duration_minutes: int = 60) -> Dict[str, Any]:
        """Create a Zoom meeting for therapy session"""
        
        # Get Zoom user ID from email
        user_id = await self._get_user_id(therapist_email)
        if not user_id:
            raise Exception(f"Zoom user not found for email: {therapist_email}")
        
        meeting_data = {
            "topic": f"Therapy Session with {client_name}",
            "type": 2,  # Scheduled meeting
            "start_time": scheduled_time.strftime("%Y-%m-%dT%H:%M:%S"),
            "duration": duration_minutes,
            "timezone": "UTC",
            "settings": {
                "host_video": True,
                "participant_video": True,
                "join_before_host": False,
                "mute_upon_entry": True,
                "watermark": False,
                "use_pmi": False,
                "approval_type": 0,  # Automatically approve
                "audio": "both",
                "auto_recording": "none",
                "waiting_room": True,
                "meeting_authentication": False
            }
        }
        
        headers = await self._get_auth_headers()
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{self.base_url}/users/{user_id}/meetings",
                json=meeting_data,
                headers=headers
            ) as response:
                if response.status == 201:
                    meeting_info = await response.json()
                    return {
                        "meeting_id": meeting_info["id"],
                        "join_url": meeting_info["join_url"],
                        "start_url": meeting_info["start_url"],
                        "password": meeting_info.get("password", ""),
                        "provider": "zoom"
                    }
                else:
                    error_text = await response.text()
                    raise Exception(f"Failed to create Zoom meeting: {error_text}")
    
    async def _get_user_id(self, email: str) -> Optional[str]:
        """Get Zoom user ID from email"""
        headers = await self._get_auth_headers()
        
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{self.base_url}/users/{email}",
                headers=headers
            ) as response:
                if response.status == 200:
                    user_info = await response.json()
                    return user_info["id"]
                return None
    
    async def _get_auth_headers(self) -> Dict[str, str]:
        """Generate JWT token for Zoom API authentication"""
        import jwt
        
        payload = {
            "iss": self.api_key,
            "exp": int((datetime.utcnow() + timedelta(hours=1)).timestamp()),
            "iat": int(datetime.utcnow().timestamp()),
            "aud": "zoom",
            "appKey": self.api_key,
            "tokenExp": int((datetime.utcnow() + timedelta(hours=1)).timestamp()),
            "alg": "HS256"
        }
        
        token = jwt.encode(payload, self.api_secret, algorithm="HS256")
        
        return {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }

class GoogleMeetService:
    def __init__(self):
        self.credentials_file = os.getenv("GOOGLE_CREDENTIALS_FILE", "credentials.json")
        self.scopes = ['https://www.googleapis.com/auth/calendar']
        
    async def create_meeting(self, therapist_email: str, client_name: str, client_email: str, scheduled_time: datetime, duration_minutes: int = 60) -> Dict[str, Any]:
        """Create a Google Meet meeting via Calendar API"""
        
        try:
            # Load credentials
            creds = self._get_credentials()
            service = build('calendar', 'v3', credentials=creds)
            
            end_time = scheduled_time + timedelta(minutes=duration_minutes)
            
            event = {
                'summary': f'Therapy Session with {client_name}',
                'description': f'Confidential therapy session between therapist and {client_name}',
                'start': {
                    'dateTime': scheduled_time.isoformat(),
                    'timeZone': 'UTC',
                },
                'end': {
                    'dateTime': end_time.isoformat(),
                    'timeZone': 'UTC',
                },
                'attendees': [
                    {'email': therapist_email},
                    {'email': client_email},
                ],
                'conferenceData': {
                    'createRequest': {
                        'requestId': f"therapy-session-{int(datetime.now().timestamp())}",
                        'conferenceSolutionKey': {
                            'type': 'hangoutsMeet'
                        }
                    }
                },
                'reminders': {
                    'useDefault': False,
                    'overrides': [
                        {'method': 'email', 'minutes': 24 * 60},  # 24 hours
                        {'method': 'popup', 'minutes': 15},       # 15 minutes
                    ],
                },
                'guestsCanModify': False,
                'guestsCanInviteOthers': False,
                'guestsCanSeeOtherGuests': False
            }
            
            # Create the event
            event_result = service.events().insert(
                calendarId='primary',
                body=event,
                conferenceDataVersion=1,
                sendUpdates='all'
            ).execute()
            
            # Extract Google Meet link
            meet_link = None
            if 'conferenceData' in event_result and 'entryPoints' in event_result['conferenceData']:
                for entry_point in event_result['conferenceData']['entryPoints']:
                    if entry_point['entryPointType'] == 'video':
                        meet_link = entry_point['uri']
                        break
            
            return {
                "meeting_id": event_result['id'],
                "join_url": meet_link,
                "event_link": event_result['htmlLink'],
                "provider": "google_meet"
            }
            
        except Exception as e:
            raise Exception(f"Failed to create Google Meet: {str(e)}")
    
    def _get_credentials(self):
        """Get Google API credentials"""
        creds = None
        token_file = "token.json"
        
        # Load existing token
        if os.path.exists(token_file):
            creds = Credentials.from_authorized_user_file(token_file, self.scopes)
        
        # If no valid credentials, get new ones
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                flow = Flow.from_client_secrets_file(self.credentials_file, self.scopes)
                flow.redirect_uri = 'urn:ietf:wg:oauth:2.0:oob'
                
                # This would need to be handled in a web flow for production
                auth_url, _ = flow.authorization_url(prompt='consent')
                raise Exception(f"Please authorize the application at: {auth_url}")
            
            # Save credentials for next run
            with open(token_file, 'w') as token:
                token.write(creds.to_json())
        
        return creds

class ExternalVideoService:
    def __init__(self):
        self.zoom_service = ZoomService()
        self.google_meet_service = GoogleMeetService()
        
    async def create_session_meeting(self, 
                                   provider: str,
                                   therapist_email: str, 
                                   client_name: str, 
                                   client_email: str,
                                   scheduled_time: datetime, 
                                   duration_minutes: int = 60) -> Dict[str, Any]:
        """Create a meeting using the specified provider"""
        
        if provider.lower() == "zoom":
            return await self.zoom_service.create_meeting(
                therapist_email, client_name, scheduled_time, duration_minutes
            )
        elif provider.lower() == "google_meet":
            return await self.google_meet_service.create_meeting(
                therapist_email, client_name, client_email, scheduled_time, duration_minutes
            )
        else:
            raise ValueError(f"Unsupported video provider: {provider}")
    
    async def send_meeting_details(self, 
                                 therapist_email: str, 
                                 client_email: str, 
                                 meeting_info: Dict[str, Any],
                                 scheduled_time: datetime) -> bool:
        """Send meeting details via email to both parties"""
        
        from app.services.email_service import send_email
        
        # Email to therapist
        therapist_subject = "New Therapy Session Scheduled"
        therapist_body = f"""
        A new therapy session has been scheduled:
        
        Date & Time: {scheduled_time.strftime('%Y-%m-%d at %H:%M UTC')}
        Meeting Link: {meeting_info['join_url']}
        Provider: {meeting_info['provider'].title()}
        
        Please join the meeting at the scheduled time.
        
        Best regards,
        BeSafe AI Team
        """
        
        # Email to client
        client_subject = "Your Therapy Session is Confirmed"
        client_body = f"""
        Your therapy session has been confirmed:
        
        Date & Time: {scheduled_time.strftime('%Y-%m-%d at %H:%M UTC')}
        Meeting Link: {meeting_info['join_url']}
        
        Please join the meeting 5 minutes before the scheduled time.
        
        If you need to reschedule or cancel, please do so at least 24 hours in advance.
        
        Best regards,
        BeSafe AI Team
        """
        
        try:
            # Send emails
            await send_email(therapist_email, therapist_subject, therapist_body)
            await send_email(client_email, client_subject, client_body)
            return True
        except Exception as e:
            print(f"Failed to send meeting emails: {str(e)}")
            return False

# Initialize service
external_video_service = ExternalVideoService()

async def create_external_meeting(provider: str, 
                                therapist_email: str, 
                                client_name: str, 
                                client_email: str,
                                scheduled_time: datetime, 
                                duration_minutes: int = 60) -> Dict[str, Any]:
    """Create an external video meeting"""
    return await external_video_service.create_session_meeting(
        provider, therapist_email, client_name, client_email, scheduled_time, duration_minutes
    )

async def send_meeting_notification(therapist_email: str, 
                                  client_email: str, 
                                  meeting_info: Dict[str, Any],
                                  scheduled_time: datetime) -> bool:
    """Send meeting details to participants"""
    return await external_video_service.send_meeting_details(
        therapist_email, client_email, meeting_info, scheduled_time
    )
