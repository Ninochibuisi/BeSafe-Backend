import csv
import io
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.graphics.shapes import Drawing
from reportlab.graphics.charts.linecharts import HorizontalLineChart
from reportlab.graphics.charts.piecharts import Pie
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from io import BytesIO
import base64

from ..models.session import Session as SessionModel, Therapist, SessionReview
from ..models.user import User


class ExportService:
    """Service for handling data exports in various formats"""
    
    def __init__(self, db: Session):
        self.db = db
    
    async def export_sessions_csv(
        self, 
        therapist_id: int, 
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        status_filter: Optional[str] = None
    ) -> str:
        """Export sessions data to CSV format"""
        
        # Build query
        query = self.db.query(SessionModel).filter(
            SessionModel.therapist_id == therapist_id
        )
        
        if start_date:
            query = query.filter(SessionModel.scheduled_date >= start_date)
        if end_date:
            query = query.filter(SessionModel.scheduled_date <= end_date)
        if status_filter:
            query = query.filter(SessionModel.status == status_filter)
            
        sessions = query.all()
        
        # Create CSV content
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Write headers
        headers = [
            'Session ID', 'Client Name', 'Client Email', 'Session Type', 
            'Status', 'Scheduled Date', 'Duration (min)', 'Cost', 
            'Payment Status', 'Location/Meeting Link', 'Notes', 'Created At'
        ]
        writer.writerow(headers)
        
        # Write data rows
        for session in sessions:
            client = self.db.query(User).filter(User.id == session.client_id).first()
            client_name = f"{client.first_name} {client.last_name}" if client else "Unknown"
            client_email = client.email if client else "Unknown"
            
            location_or_link = session.location_address if session.session_type == 'in_person' else session.meeting_link
            
            row = [
                session.id,
                client_name,
                client_email,
                session.session_type.replace('_', ' ').title(),
                session.status.replace('_', ' ').title(),
                session.scheduled_date.strftime('%Y-%m-%d %H:%M'),
                session.duration_minutes,
                f"${session.cost:.2f}",
                session.payment_status.replace('_', ' ').title(),
                location_or_link or 'N/A',
                session.therapist_notes or 'No notes',
                session.created_at.strftime('%Y-%m-%d %H:%M')
            ]
            writer.writerow(row)
        
        return output.getvalue()
    
    async def export_client_data_csv(
        self, 
        therapist_id: int,
        include_personal_info: bool = False
    ) -> str:
        """Export client data to CSV format with privacy options"""
        
        # Get all clients who have sessions with this therapist
        clients_query = self.db.query(User).join(
            SessionModel, User.id == SessionModel.client_id
        ).filter(
            SessionModel.therapist_id == therapist_id
        ).distinct()
        
        clients = clients_query.all()
        
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Headers based on privacy settings
        if include_personal_info:
            headers = [
                'Client ID', 'First Name', 'Last Name', 'Email', 'Phone',
                'Total Sessions', 'Completed Sessions', 'Total Spent',
                'Average Rating Given', 'Last Session Date', 'Registration Date'
            ]
        else:
            headers = [
                'Client ID', 'Initials', 'Total Sessions', 'Completed Sessions',
                'Total Spent', 'Average Rating Given', 'Last Session Date'
            ]
        
        writer.writerow(headers)
        
        for client in clients:
            # Calculate client statistics
            sessions = self.db.query(SessionModel).filter(
                SessionModel.client_id == client.id,
                SessionModel.therapist_id == therapist_id
            ).all()
            
            total_sessions = len(sessions)
            completed_sessions = len([s for s in sessions if s.status == 'completed'])
            total_spent = sum(s.cost for s in sessions if s.payment_status == 'paid')
            
            # Get average rating
            reviews = self.db.query(SessionReview).join(
                SessionModel, SessionReview.session_id == SessionModel.id
            ).filter(
                SessionModel.client_id == client.id,
                SessionModel.therapist_id == therapist_id
            ).all()
            
            avg_rating = sum(r.rating for r in reviews) / len(reviews) if reviews else 0
            
            last_session = max(sessions, key=lambda s: s.scheduled_date) if sessions else None
            last_session_date = last_session.scheduled_date.strftime('%Y-%m-%d') if last_session else 'N/A'
            
            if include_personal_info:
                row = [
                    client.id,
                    client.first_name,
                    client.last_name,
                    client.email,
                    getattr(client, 'phone', 'N/A'),
                    total_sessions,
                    completed_sessions,
                    f"${total_spent:.2f}",
                    f"{avg_rating:.1f}" if avg_rating > 0 else 'N/A',
                    last_session_date,
                    client.created_at.strftime('%Y-%m-%d')
                ]
            else:
                initials = f"{client.first_name[0]}.{client.last_name[0]}." if client.first_name and client.last_name else "N.A."
                row = [
                    client.id,
                    initials,
                    total_sessions,
                    completed_sessions,
                    f"${total_spent:.2f}",
                    f"{avg_rating:.1f}" if avg_rating > 0 else 'N/A',
                    last_session_date
                ]
            
            writer.writerow(row)
        
        return output.getvalue()
    
    async def generate_analytics_report_pdf(
        self, 
        therapist_id: int,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> bytes:
        """Generate comprehensive analytics report in PDF format"""
        
        if not start_date:
            start_date = datetime.now() - timedelta(days=30)
        if not end_date:
            end_date = datetime.now()
        
        # Get therapist info
        therapist = self.db.query(Therapist).filter(Therapist.id == therapist_id).first()
        if not therapist:
            raise ValueError("Therapist not found")
        
        # Create PDF buffer
        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4)
        styles = getSampleStyleSheet()
        story = []
        
        # Title
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=24,
            spaceAfter=30,
            textColor=colors.HexColor('#059669')
        )
        
        story.append(Paragraph(f"Therapist Analytics Report", title_style))
        story.append(Paragraph(f"Dr. {therapist.first_name} {therapist.last_name}", styles['Heading2']))
        story.append(Paragraph(f"Report Period: {start_date.strftime('%B %d, %Y')} - {end_date.strftime('%B %d, %Y')}", styles['Normal']))
        story.append(Spacer(1, 20))
        
        # Get session data for the period
        sessions = self.db.query(SessionModel).filter(
            SessionModel.therapist_id == therapist_id,
            SessionModel.scheduled_date >= start_date,
            SessionModel.scheduled_date <= end_date
        ).all()
        
        # Calculate statistics
        total_sessions = len(sessions)
        completed_sessions = len([s for s in sessions if s.status == 'completed'])
        cancelled_sessions = len([s for s in sessions if s.status == 'cancelled'])
        total_revenue = sum(s.cost for s in sessions if s.payment_status == 'paid')
        
        # Session type breakdown
        video_sessions = len([s for s in sessions if s.session_type == 'video_call'])
        in_person_sessions = len([s for s in sessions if s.session_type == 'in_person'])
        
        # Summary statistics table
        summary_data = [
            ['Metric', 'Value'],
            ['Total Sessions', str(total_sessions)],
            ['Completed Sessions', str(completed_sessions)],
            ['Cancelled Sessions', str(cancelled_sessions)],
            ['Completion Rate', f"{(completed_sessions/total_sessions*100):.1f}%" if total_sessions > 0 else "0%"],
            ['Total Revenue', f"${total_revenue:.2f}"],
            ['Average Revenue per Session', f"${(total_revenue/completed_sessions):.2f}" if completed_sessions > 0 else "$0.00"],
            ['Video Call Sessions', str(video_sessions)],
            ['In-Person Sessions', str(in_person_sessions)]
        ]
        
        summary_table = Table(summary_data, colWidths=[3*inch, 2*inch])
        summary_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#059669')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 12),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black)
        ]))
        
        story.append(Paragraph("Summary Statistics", styles['Heading2']))
        story.append(summary_table)
        story.append(Spacer(1, 20))
        
        # Session status breakdown
        status_counts = {}
        for session in sessions:
            status = session.status.replace('_', ' ').title()
            status_counts[status] = status_counts.get(status, 0) + 1
        
        if status_counts:
            status_data = [['Status', 'Count', 'Percentage']]
            for status, count in status_counts.items():
                percentage = (count / total_sessions * 100) if total_sessions > 0 else 0
                status_data.append([status, str(count), f"{percentage:.1f}%"])
            
            status_table = Table(status_data, colWidths=[2*inch, 1*inch, 1*inch])
            status_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#059669')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 12),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                ('GRID', (0, 0), (-1, -1), 1, colors.black)
            ]))
            
            story.append(Paragraph("Session Status Breakdown", styles['Heading2']))
            story.append(status_table)
            story.append(Spacer(1, 20))
        
        # Recent sessions table
        recent_sessions = sorted(sessions, key=lambda s: s.scheduled_date, reverse=True)[:10]
        
        if recent_sessions:
            session_data = [['Date', 'Client', 'Type', 'Status', 'Revenue']]
            for session in recent_sessions:
                client = self.db.query(User).filter(User.id == session.client_id).first()
                client_name = f"{client.first_name} {client.last_name}" if client else "Unknown"
                
                session_data.append([
                    session.scheduled_date.strftime('%m/%d/%Y'),
                    client_name,
                    session.session_type.replace('_', ' ').title(),
                    session.status.replace('_', ' ').title(),
                    f"${session.cost:.2f}" if session.payment_status == 'paid' else "$0.00"
                ])
            
            session_table = Table(session_data, colWidths=[1*inch, 1.5*inch, 1*inch, 1*inch, 0.8*inch])
            session_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#059669')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('FONTSIZE', (0, 1), (-1, -1), 9),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                ('GRID', (0, 0), (-1, -1), 1, colors.black)
            ]))
            
            story.append(Paragraph("Recent Sessions", styles['Heading2']))
            story.append(session_table)
        
        # Footer
        story.append(Spacer(1, 30))
        footer_style = ParagraphStyle(
            'Footer',
            parent=styles['Normal'],
            fontSize=10,
            textColor=colors.grey
        )
        story.append(Paragraph(f"Report generated on {datetime.now().strftime('%B %d, %Y at %I:%M %p')}", footer_style))
        story.append(Paragraph("BeSafe AI - Therapy Session Management Platform", footer_style))
        
        # Build PDF
        doc.build(story)
        buffer.seek(0)
        return buffer.getvalue()
    
    async def export_financial_summary_csv(
        self, 
        therapist_id: int,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> str:
        """Export financial summary to CSV format"""
        
        if not start_date:
            start_date = datetime.now() - timedelta(days=365)  # Last year
        if not end_date:
            end_date = datetime.now()
        
        # Get paid sessions in the date range
        sessions = self.db.query(SessionModel).filter(
            SessionModel.therapist_id == therapist_id,
            SessionModel.scheduled_date >= start_date,
            SessionModel.scheduled_date <= end_date,
            SessionModel.payment_status == 'paid'
        ).order_by(SessionModel.scheduled_date).all()
        
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Write headers
        headers = [
            'Date', 'Session ID', 'Client Name', 'Session Type', 
            'Duration (min)', 'Amount', 'Payment Method', 'Status'
        ]
        writer.writerow(headers)
        
        total_revenue = 0
        
        # Write data rows
        for session in sessions:
            client = self.db.query(User).filter(User.id == session.client_id).first()
            client_name = f"{client.first_name} {client.last_name}" if client else "Unknown"
            
            row = [
                session.scheduled_date.strftime('%Y-%m-%d'),
                session.id,
                client_name,
                session.session_type.replace('_', ' ').title(),
                session.duration_minutes,
                f"${session.cost:.2f}",
                'Stripe',  # Assuming all payments through Stripe
                session.status.replace('_', ' ').title()
            ]
            writer.writerow(row)
            total_revenue += session.cost
        
        # Add summary row
        writer.writerow([])
        writer.writerow(['TOTAL REVENUE', '', '', '', '', f"${total_revenue:.2f}", '', ''])
        writer.writerow(['TOTAL SESSIONS', len(sessions), '', '', '', '', '', ''])
        writer.writerow(['AVERAGE PER SESSION', f"${(total_revenue/len(sessions)):.2f}" if sessions else "$0.00", '', '', '', '', '', ''])
        
        return output.getvalue()
