import os
import smtplib
from email.mime.text import MimeText
from email.mime.multipart import MimeMultipart
from email.mime.base import MimeBase
from email import encoders
import aiosmtplib
from typing import Optional, List
import asyncio

class EmailService:
    def __init__(self):
        self.smtp_server = os.getenv("SMTP_SERVER", "smtp.gmail.com")
        self.smtp_port = int(os.getenv("SMTP_PORT", "587"))
        self.email = os.getenv("SMTP_EMAIL")
        self.password = os.getenv("SMTP_PASSWORD")
        self.from_name = os.getenv("FROM_NAME", "BeSafe AI")
        
    async def send_email(self, 
                        to_email: str, 
                        subject: str, 
                        body: str, 
                        html_body: Optional[str] = None,
                        attachments: Optional[List[str]] = None) -> bool:
        """Send email using SMTP"""
        
        try:
            # Create message
            msg = MimeMultipart('alternative')
            msg['From'] = f"{self.from_name} <{self.email}>"
            msg['To'] = to_email
            msg['Subject'] = subject
            
            # Add text body
            text_part = MimeText(body, 'plain')
            msg.attach(text_part)
            
            # Add HTML body if provided
            if html_body:
                html_part = MimeText(html_body, 'html')
                msg.attach(html_part)
            
            # Add attachments if provided
            if attachments:
                for file_path in attachments:
                    if os.path.exists(file_path):
                        with open(file_path, "rb") as attachment:
                            part = MimeBase('application', 'octet-stream')
                            part.set_payload(attachment.read())
                            encoders.encode_base64(part)
                            part.add_header(
                                'Content-Disposition',
                                f'attachment; filename= {os.path.basename(file_path)}'
                            )
                            msg.attach(part)
            
            # Send email
            await aiosmtplib.send(
                msg,
                hostname=self.smtp_server,
                port=self.smtp_port,
                start_tls=True,
                username=self.email,
                password=self.password
            )
            
            return True
            
        except Exception as e:
            print(f"Failed to send email: {str(e)}")
            return False
    
    async def send_session_confirmation_email(self, 
                                            to_email: str, 
                                            client_name: str,
                                            therapist_name: str,
                                            session_date: str,
                                            session_time: str,
                                            meeting_link: Optional[str] = None,
                                            location: Optional[str] = None) -> bool:
        """Send session confirmation email with professional template"""
        
        subject = "Your Therapy Session is Confirmed - BeSafe AI"
        
        # Text version
        text_body = f"""
Dear {client_name},

Your therapy session has been confirmed with the following details:

Therapist: {therapist_name}
Date: {session_date}
Time: {session_time}
"""
        
        if meeting_link:
            text_body += f"Meeting Link: {meeting_link}\n"
            text_body += "\nPlease join the meeting 5 minutes before your scheduled time.\n"
        elif location:
            text_body += f"Location: {location}\n"
            text_body += "\nPlease arrive 10 minutes early for your appointment.\n"
        
        text_body += """
Important Reminders:
- Sessions must be cancelled at least 24 hours in advance
- Please ensure you have a stable internet connection for video sessions
- Keep your session details confidential

If you need to reschedule or have any questions, please contact us through the app.

Best regards,
The BeSafe AI Team
        """
        
        # HTML version
        html_body = f"""
<!DOCTYPE html>
<html>
<head>
    <style>
        body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
        .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
        .header {{ background: linear-gradient(135deg, #10b981, #059669); color: white; padding: 30px; text-align: center; border-radius: 10px 10px 0 0; }}
        .content {{ background: #f9fafb; padding: 30px; border-radius: 0 0 10px 10px; }}
        .session-details {{ background: white; padding: 20px; border-radius: 8px; margin: 20px 0; border-left: 4px solid #10b981; }}
        .meeting-link {{ background: #10b981; color: white; padding: 15px; text-align: center; border-radius: 8px; margin: 20px 0; }}
        .meeting-link a {{ color: white; text-decoration: none; font-weight: bold; }}
        .footer {{ text-align: center; margin-top: 30px; color: #666; font-size: 14px; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>Session Confirmed</h1>
            <p>Your therapy session is all set!</p>
        </div>
        <div class="content">
            <p>Dear {client_name},</p>
            <p>Your therapy session has been confirmed with the following details:</p>
            
            <div class="session-details">
                <h3>Session Details</h3>
                <p><strong>Therapist:</strong> {therapist_name}</p>
                <p><strong>Date:</strong> {session_date}</p>
                <p><strong>Time:</strong> {session_time}</p>
"""
        
        if meeting_link:
            html_body += f"""
                <p><strong>Session Type:</strong> Video Call</p>
            </div>
            <div class="meeting-link">
                <p><strong>Join Your Session</strong></p>
                <a href="{meeting_link}" target="_blank">Click Here to Join Meeting</a>
                <p style="font-size: 12px; margin-top: 10px;">Please join 5 minutes before your scheduled time</p>
            </div>
            """
        elif location:
            html_body += f"""
                <p><strong>Session Type:</strong> In-Person</p>
                <p><strong>Location:</strong> {location}</p>
            </div>
            <p><strong>Please arrive 10 minutes early for your appointment.</strong></p>
            """
        
        html_body += """
            <div style="background: #fef3c7; padding: 15px; border-radius: 8px; margin: 20px 0;">
                <h4 style="color: #92400e; margin: 0 0 10px 0;">Important Reminders:</h4>
                <ul style="color: #92400e; margin: 0;">
                    <li>Sessions must be cancelled at least 24 hours in advance</li>
                    <li>Please ensure you have a stable internet connection for video sessions</li>
                    <li>Keep your session details confidential</li>
                </ul>
            </div>
            
            <p>If you need to reschedule or have any questions, please contact us through the app.</p>
            
            <div class="footer">
                <p>Best regards,<br>The BeSafe AI Team</p>
                <p style="font-size: 12px;">This is an automated message. Please do not reply to this email.</p>
            </div>
        </div>
    </div>
</body>
</html>
        """
        
        return await self.send_email(to_email, subject, text_body, html_body)
    
    async def send_therapist_notification_email(self,
                                              to_email: str,
                                              therapist_name: str,
                                              client_name: str,
                                              session_date: str,
                                              session_time: str,
                                              meeting_link: Optional[str] = None,
                                              location: Optional[str] = None) -> bool:
        """Send session notification to therapist"""
        
        subject = "New Session Booked - BeSafe AI"
        
        text_body = f"""
Dear {therapist_name},

A new therapy session has been booked with the following details:

Client: {client_name}
Date: {session_date}
Time: {session_time}
"""
        
        if meeting_link:
            text_body += f"Meeting Link: {meeting_link}\n"
        elif location:
            text_body += f"Location: {location}\n"
        
        text_body += """
Please prepare for the session and join on time.

You can manage your sessions through the therapist dashboard.

Best regards,
The BeSafe AI Team
        """
        
        return await self.send_email(to_email, subject, text_body)

# Initialize service
email_service = EmailService()

async def send_email(to_email: str, subject: str, body: str, html_body: Optional[str] = None) -> bool:
    """Send a basic email"""
    return await email_service.send_email(to_email, subject, body, html_body)

async def send_session_confirmation(to_email: str, 
                                  client_name: str,
                                  therapist_name: str,
                                  session_date: str,
                                  session_time: str,
                                  meeting_link: Optional[str] = None,
                                  location: Optional[str] = None) -> bool:
    """Send session confirmation email"""
    return await email_service.send_session_confirmation_email(
        to_email, client_name, therapist_name, session_date, session_time, meeting_link, location
    )

async def send_therapist_notification(to_email: str,
                                    therapist_name: str,
                                    client_name: str,
                                    session_date: str,
                                    session_time: str,
                                    meeting_link: Optional[str] = None,
                                    location: Optional[str] = None) -> bool:
    """Send notification to therapist"""
    return await email_service.send_therapist_notification_email(
        to_email, therapist_name, client_name, session_date, session_time, meeting_link, location
    )
