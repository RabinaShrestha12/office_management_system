"""
Certificate management and generation views.
Handles certificate creation, retrieval, and PDF generation.
"""
from django.http import HttpResponse
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from io import BytesIO
from django.conf import settings
import os
from datetime import datetime, date
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from ..models import Certificate
from ..serializers import CertificateSerializer
from reportlab.platypus import Paragraph, Frame, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_JUSTIFY
from reportlab.lib.units import mm
import logging

logger = logging.getLogger(__name__)


def generate_certificate_pdf(cert_id):
    """
    Generate a professional PDF certificate.
    
    Args:
        cert_id: Certificate ID
        
    Returns:
        BytesIO: PDF buffer or None if error
    """
    try:
        cert = Certificate.objects.get(id=cert_id)
    except Certificate.DoesNotExist:
        return None

    try:
        buffer = BytesIO()
        p = canvas.Canvas(buffer, pagesize=A4)
        width, height = A4

        # ---------- BORDER ----------
        margin = 30
        p.setLineWidth(3)
        p.rect(margin, margin, width - 2 * margin, height - 2 * margin)

        # ---------- BACKGROUND LOGO (if exists) ----------
        logo_path = os.path.join(settings.BASE_DIR, "myapp", "media", "Lunar IT Logo.png")
        if os.path.exists(logo_path):
            logo_width = 300
            logo_height = 300
            p.saveState()
            try:
                p.setFillAlpha(0.15)
            except:
                pass
            p.drawImage(
                logo_path,
                (width - logo_width) / 2,
                (height - logo_height) / 2,
                width=logo_width,
                height=logo_height,
                preserveAspectRatio=True,
                mask='auto'
            )
            p.restoreState()

        # ---------- TITLE ----------
        p.setFont("Helvetica-Bold", 30)
        p.drawCentredString(width / 2, height - 100, "Certificate of Completion")

        # ---------- BODY PARAGRAPH ----------
        body_text = f"""
        <b>This is to certify that {cert.name}</b> has successfully completed the role of 
        <i>{cert.role_field}</i> at <b>{cert.company}</b>.<br/><br/>
        The internship program commenced on <b>{cert.joined_date.strftime('%d %B %Y')}</b> 
        and concluded on <b>{cert.end_date.strftime('%d %B %Y')}</b>, covering a total of 
        <b>{cert.working_days} working days</b>.<br/><br/>
        During this period, <b>{cert.name}</b> demonstrated remarkable commitment, dedication, 
        and professionalism towards all assigned tasks. We proudly recognize their hard work 
        and achievements during the internship program.
        """

        # Style with justification and line spacing
        styles = getSampleStyleSheet()
        style = ParagraphStyle(
            name="CertificateBody",
            parent=styles["Normal"],
            fontSize=14,
            leading=24,  # line spacing
            alignment=TA_JUSTIFY,
        )
        paragraph = Paragraph(body_text, style)

        # Frame inside the border
        frame_x = margin + 15*mm
        frame_y = margin + 100
        frame_width = width - 2*margin - 30*mm
        frame_height = height - 250

        frame = Frame(frame_x, frame_y, frame_width, frame_height, showBoundary=0)
        frame.addFromList([paragraph], p)

        # ---------- SIGNATURE ----------
        sig_width = 180
        sig_height = 60
        sig_y = margin + 40
        sig_x = (width - sig_width) / 2

        p.setLineWidth(1)
        p.line(sig_x, sig_y + sig_height + 25, sig_x + sig_width, sig_y + sig_height + 25)

        p.setFont("Helvetica-Bold", 12)
        p.drawCentredString(sig_x + sig_width / 2, sig_y + sig_height + 10, "Supervisor Signature")

        if cert.supervisor_signature:
            signature_path = os.path.join(settings.MEDIA_ROOT, str(cert.supervisor_signature))
            if os.path.exists(signature_path):
                try:
                    p.drawImage(signature_path, sig_x, sig_y, width=sig_width, height=sig_height,
                               preserveAspectRatio=True, mask='auto')
                except:
                    logger.warning(f"Could not load signature image for certificate {cert_id}")

        # ---------- SAVE PDF ----------
        p.showPage()
        p.save()
        buffer.seek(0)
        return buffer

    except Exception as e:
        logger.error(f"Error generating PDF: {str(e)}")
        return None


def generate_certificate(request, cert_id):
    """
    HTTP view to download certificate as PDF.
    
    Args:
        request: HTTP request
        cert_id: Certificate ID
        
    Returns:
        HttpResponse: PDF file or error response
    """
    try:
        # Verify certificate exists
        try:
            cert = Certificate.objects.get(id=cert_id)
        except Certificate.DoesNotExist:
            return HttpResponse("Certificate not found", status=404)

        # Generate PDF
        buffer = generate_certificate_pdf(cert_id)
        if buffer is None:
            return HttpResponse("Error generating certificate", status=500)

        response = HttpResponse(buffer, content_type="application/pdf")
        response['Content-Disposition'] = f'attachment; filename="certificate_{cert_id}.pdf"'
        logger.info(f"Certificate {cert_id} downloaded")
        return response

    except Exception as e:
        logger.error(f"Error in generate_certificate: {str(e)}")
        return HttpResponse(f"Error generating certificate: {str(e)}", status=500)


# ==================== CERTIFICATE CRUD ====================
@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def certificates(request):
    """
    GET: Retrieve certificates (admins see all, others see their own)
    POST: Create new certificate (admin only)
    """
    if request.method == 'GET':
        try:
            if request.user.role == 'admin':
                # Admins can see all certificates
                certs = Certificate.objects.all().order_by('-joined_date')
            else:
                # Others can only see their own certificates
                certs = Certificate.objects.filter(name=request.user.get_full_name()).order_by('-joined_date')

            serializer = CertificateSerializer(certs, many=True)
            return Response(
                {
                    'message': "Certificates retrieved successfully.",
                    'certificates': serializer.data,
                    'count': certs.count()
                },
                status=status.HTTP_200_OK
            )

        except Exception as e:
            logger.error(f"Error retrieving certificates: {str(e)}")
            return Response(
                {'error': "Failed to fetch certificates"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    elif request.method == 'POST':
        try:
            # Only admins can create certificates
            if request.user.role != 'admin':
                return Response(
                    {'error': "Only admin can create certificates"},
                    status=status.HTTP_403_FORBIDDEN
                )

            data = request.data
            name = data.get('name', '').strip()
            company = data.get('company', '').strip()
            role_field = data.get('role_field', '').strip()
            joined_date_str = data.get('joined_date')
            end_date_str = data.get('end_date')
            working_days = data.get('working_days')
            supervisor_signature = data.get('supervisor_signature')

            # Validation
            if not all([name, company, role_field, joined_date_str, end_date_str, working_days]):
                return Response(
                    {'error': "name, company, role_field, joined_date, end_date, and working_days are required"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Parse and validate dates
            try:
                joined_date = datetime.strptime(joined_date_str, "%Y-%m-%d").date()
            except (TypeError, ValueError):
                return Response(
                    {"error": "Invalid joined_date format. Use YYYY-MM-DD"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            try:
                end_date = datetime.strptime(end_date_str, "%Y-%m-%d").date()
            except (TypeError, ValueError):
                return Response(
                    {"error": "Invalid end_date format. Use YYYY-MM-DD"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Validate date order
            if end_date <= joined_date:
                return Response(
                    {'error': "End date must be after joined date"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Validate working_days
            try:
                working_days = int(working_days)
                if working_days <= 0:
                    return Response(
                        {'error': "working_days must be greater than zero"},
                        status=status.HTTP_400_BAD_REQUEST
                    )
            except (TypeError, ValueError):
                return Response(
                    {'error': "Invalid working_days format"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Prepare data
            cert_data = {
                "name": name,
                "company": company,
                "role_field": role_field,
                "joined_date": joined_date,
                "end_date": end_date,
                "working_days": working_days,
                "supervisor_signature": supervisor_signature
            }

            serializer = CertificateSerializer(data=cert_data)
            if serializer.is_valid():
                serializer.save()
                logger.info(f"Certificate created for {name} by admin {request.user.username}")
                return Response(
                    {'message': "Certificate created successfully.", 'certificate': serializer.data},
                    status=status.HTTP_201_CREATED
                )
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        except Exception as e:
            logger.error(f"Error creating certificate: {str(e)}")
            return Response(
                {'error': "Failed to create certificate"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

