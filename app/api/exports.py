from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from typing import Optional
import io

from ..database import get_db
from ..services.export_service import ExportService
from ..services.auth_service import get_current_user
from ..models.user import User
from ..models.session import Therapist

router = APIRouter(prefix="/exports", tags=["exports"])


@router.get("/sessions/csv")
async def export_sessions_csv(
    start_date: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
    status_filter: Optional[str] = Query(None, description="Filter by session status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Export sessions data to CSV format"""
    
    # Get therapist profile
    therapist = db.query(Therapist).filter(Therapist.user_id == current_user.id).first()
    if not therapist:
        raise HTTPException(status_code=404, detail="Therapist profile not found")
    
    # Parse dates
    start_dt = None
    end_dt = None
    
    if start_date:
        try:
            start_dt = datetime.strptime(start_date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid start date format. Use YYYY-MM-DD")
    
    if end_date:
        try:
            end_dt = datetime.strptime(end_date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid end date format. Use YYYY-MM-DD")
    
    # Generate CSV
    export_service = ExportService(db)
    csv_content = await export_service.export_sessions_csv(
        therapist_id=therapist.id,
        start_date=start_dt,
        end_date=end_dt,
        status_filter=status_filter
    )
    
    # Create filename with current date
    filename = f"sessions_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    
    # Return CSV as streaming response
    return StreamingResponse(
        io.StringIO(csv_content),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


@router.get("/clients/csv")
async def export_clients_csv(
    include_personal_info: bool = Query(False, description="Include personal information (requires additional permissions)"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Export client data to CSV format with privacy options"""
    
    # Get therapist profile
    therapist = db.query(Therapist).filter(Therapist.user_id == current_user.id).first()
    if not therapist:
        raise HTTPException(status_code=404, detail="Therapist profile not found")
    
    # Generate CSV
    export_service = ExportService(db)
    csv_content = await export_service.export_client_data_csv(
        therapist_id=therapist.id,
        include_personal_info=include_personal_info
    )
    
    # Create filename
    privacy_suffix = "_full" if include_personal_info else "_anonymous"
    filename = f"clients_export{privacy_suffix}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    
    # Return CSV as streaming response
    return StreamingResponse(
        io.StringIO(csv_content),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


@router.get("/financial/csv")
async def export_financial_summary_csv(
    start_date: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Export financial summary to CSV format"""
    
    # Get therapist profile
    therapist = db.query(Therapist).filter(Therapist.user_id == current_user.id).first()
    if not therapist:
        raise HTTPException(status_code=404, detail="Therapist profile not found")
    
    # Parse dates
    start_dt = None
    end_dt = None
    
    if start_date:
        try:
            start_dt = datetime.strptime(start_date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid start date format. Use YYYY-MM-DD")
    
    if end_date:
        try:
            end_dt = datetime.strptime(end_date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid end date format. Use YYYY-MM-DD")
    
    # Generate CSV
    export_service = ExportService(db)
    csv_content = await export_service.export_financial_summary_csv(
        therapist_id=therapist.id,
        start_date=start_dt,
        end_date=end_dt
    )
    
    # Create filename
    filename = f"financial_summary_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    
    # Return CSV as streaming response
    return StreamingResponse(
        io.StringIO(csv_content),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


@router.get("/analytics/pdf")
async def export_analytics_report_pdf(
    start_date: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Generate comprehensive analytics report in PDF format"""
    
    # Get therapist profile
    therapist = db.query(Therapist).filter(Therapist.user_id == current_user.id).first()
    if not therapist:
        raise HTTPException(status_code=404, detail="Therapist profile not found")
    
    # Parse dates
    start_dt = None
    end_dt = None
    
    if start_date:
        try:
            start_dt = datetime.strptime(start_date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid start date format. Use YYYY-MM-DD")
    
    if end_date:
        try:
            end_dt = datetime.strptime(end_date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid end date format. Use YYYY-MM-DD")
    
    # Generate PDF
    export_service = ExportService(db)
    try:
        pdf_content = await export_service.generate_analytics_report_pdf(
            therapist_id=therapist.id,
            start_date=start_dt,
            end_date=end_dt
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate PDF report: {str(e)}")
    
    # Create filename
    filename = f"analytics_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    
    # Return PDF as streaming response
    return StreamingResponse(
        io.BytesIO(pdf_content),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


@router.get("/bulk/all-data")
async def export_all_data_zip(
    start_date: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
    include_personal_info: bool = Query(False, description="Include personal information in client export"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Export all data in a ZIP file containing multiple formats"""
    import zipfile
    from io import BytesIO
    
    # Get therapist profile
    therapist = db.query(Therapist).filter(Therapist.user_id == current_user.id).first()
    if not therapist:
        raise HTTPException(status_code=404, detail="Therapist profile not found")
    
    # Parse dates
    start_dt = None
    end_dt = None
    
    if start_date:
        try:
            start_dt = datetime.strptime(start_date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid start date format. Use YYYY-MM-DD")
    
    if end_date:
        try:
            end_dt = datetime.strptime(end_date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid end date format. Use YYYY-MM-DD")
    
    # Create ZIP file in memory
    zip_buffer = BytesIO()
    
    try:
        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
            export_service = ExportService(db)
            
            # Add sessions CSV
            sessions_csv = await export_service.export_sessions_csv(
                therapist_id=therapist.id,
                start_date=start_dt,
                end_date=end_dt
            )
            zip_file.writestr("sessions_export.csv", sessions_csv)
            
            # Add clients CSV
            clients_csv = await export_service.export_client_data_csv(
                therapist_id=therapist.id,
                include_personal_info=include_personal_info
            )
            privacy_suffix = "_full" if include_personal_info else "_anonymous"
            zip_file.writestr(f"clients_export{privacy_suffix}.csv", clients_csv)
            
            # Add financial CSV
            financial_csv = await export_service.export_financial_summary_csv(
                therapist_id=therapist.id,
                start_date=start_dt,
                end_date=end_dt
            )
            zip_file.writestr("financial_summary.csv", financial_csv)
            
            # Add analytics PDF
            try:
                analytics_pdf = await export_service.generate_analytics_report_pdf(
                    therapist_id=therapist.id,
                    start_date=start_dt,
                    end_date=end_dt
                )
                zip_file.writestr("analytics_report.pdf", analytics_pdf)
            except Exception as e:
                # If PDF generation fails, add a text file with the error
                error_msg = f"PDF generation failed: {str(e)}\nPlease try exporting the analytics report separately."
                zip_file.writestr("analytics_report_error.txt", error_msg)
            
            # Add export metadata
            metadata = f"""BeSafe AI - Data Export
Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
Therapist: Dr. {therapist.first_name} {therapist.last_name}
Date Range: {start_date or 'All time'} to {end_date or 'Present'}
Personal Info Included: {'Yes' if include_personal_info else 'No'}

Files included:
- sessions_export.csv: All session data
- clients_export{privacy_suffix}.csv: Client information and statistics
- financial_summary.csv: Revenue and payment information
- analytics_report.pdf: Comprehensive analytics report (if available)

For questions about this export, please contact support.
"""
            zip_file.writestr("README.txt", metadata)
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create export package: {str(e)}")
    
    zip_buffer.seek(0)
    
    # Create filename
    filename = f"besafe_data_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
    
    # Return ZIP as streaming response
    return StreamingResponse(
        zip_buffer,
        media_type="application/zip",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )
