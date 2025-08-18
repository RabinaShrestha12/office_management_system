"""
Salary management views for trainers.
Handles salary creation, updates, calculations, and reporting.
"""
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from datetime import datetime, date
from decimal import Decimal, ROUND_HALF_UP
from django.db.models import Sum, Q
from django.db import transaction
import logging

from ..models import TrainerSalary, Trainer
from ..serializers import TrainerSalarySerializer

logger = logging.getLogger(__name__)


def calculate_salary(base_amount, salary_type, completed_students_count=None, percentage_ratio=None, paid_amount=Decimal('0.00')):
    """
    Calculate salary components based on salary type.
    
    Args:
        base_amount: Base salary amount
        salary_type: 'FIXED' or 'PERCENTAGE'
        completed_students_count: Number of completed students (for PERCENTAGE type)
        percentage_ratio: Percentage per student (for PERCENTAGE type)
        paid_amount: Amount already paid
        
    Returns:
        dict: Contains total_amount, due_amount, and salary_status
    """
    base_amount = Decimal(str(base_amount))
    paid_amount = Decimal(str(paid_amount))
    
    if salary_type == "FIXED":
        total_amount = base_amount
    elif salary_type == "PERCENTAGE":
        if not completed_students_count or not percentage_ratio:
            raise ValueError("completed_students_count and percentage_ratio required for PERCENTAGE type")
        
        total_amount = (base_amount * Decimal(str(completed_students_count)) * 
                       (Decimal(str(percentage_ratio)) / Decimal('100')))
    else:
        raise ValueError("Invalid salary type")
    
    total_amount = total_amount.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    due_amount = max(total_amount - paid_amount, Decimal('0.00')).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    salary_status = 'paid' if due_amount == Decimal('0.00') else 'pending'
    
    return {
        'total_amount': total_amount,
        'due_amount': due_amount,
        'salary_status': salary_status
    }



# ==================== CREATE/GET TRAINER SALARIES ====================
@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def trainer_salaries(request):
    """
    GET: Retrieve trainer salaries (trainers see their own, admins see all)
    POST: Create new salary record (admin only)
    """
    if request.method == 'GET':
        try:
            if request.user.role == 'trainer':
                # Trainers can only view their own salaries
                try:
                    trainer = Trainer.objects.get(user=request.user)
                    salaries = TrainerSalary.objects.filter(trainer=trainer).order_by('-month')
                except Trainer.DoesNotExist:
                    return Response(
                        {'error': "Trainer profile not found"},
                        status=status.HTTP_404_NOT_FOUND
                    )
            elif request.user.role == 'admin':
                # Admins can view all salaries or filter by trainer
                trainer_id = request.query_params.get('trainer_id')
                if trainer_id:
                    try:
                        trainer = Trainer.objects.get(id=trainer_id)
                        salaries = TrainerSalary.objects.filter(trainer=trainer).order_by('-month')
                    except Trainer.DoesNotExist:
                        return Response(
                            {'error': "Trainer not found"},
                            status=status.HTTP_404_NOT_FOUND
                        )
                else:
                    salaries = TrainerSalary.objects.all().order_by('-month')
            else:
                return Response(
                    {'error': "Permission denied"},
                    status=status.HTTP_403_FORBIDDEN
                )

            serializer = TrainerSalarySerializer(salaries, many=True)
            return Response(
                {
                    'message': "Salaries retrieved successfully.",
                    'salaries': serializer.data,
                    'count': salaries.count()
                },
                status=status.HTTP_200_OK
            )

        except Exception as e:
            logger.error(f"Error retrieving salaries: {str(e)}")
            return Response(
                {'error': "Failed to retrieve salaries"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    elif request.method == 'POST':
        try:
            # Only admins can create salary records
            if request.user.role != 'admin':
                return Response(
                    {'error': "Only admin can create salary records"},
                    status=status.HTTP_403_FORBIDDEN
                )

            data = request.data
            trainer_id = data.get('trainer')
            salary_type = data.get('salary_type')
            month_str = data.get('month')
            payment_date_str = data.get('payment_date')
            base_amount = data.get('base_amount')
            paid_amount = Decimal(str(data.get('paid_amount', '0.00')))
            completed_students_count = data.get('completed_students_count')
            percentage_ratio = data.get('percentage_ratio')

            # Validation
            if not all([trainer_id, salary_type, month_str, base_amount]):
                return Response(
                    {'error': "trainer, salary_type, month, and base_amount are required"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Validate trainer
            try:
                trainer = Trainer.objects.get(id=trainer_id)
            except Trainer.DoesNotExist:
                return Response(
                    {'error': "Trainer not found"},
                    status=status.HTTP_404_NOT_FOUND
                )

            # Validate base_amount
            try:
                base_amount = Decimal(str(base_amount))
                if base_amount <= 0:
                    return Response(
                        {'error': "base_amount must be greater than zero"},
                        status=status.HTTP_400_BAD_REQUEST
                    )
            except:
                return Response(
                    {'error': "Invalid base_amount format"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Parse dates
            try:
                month = datetime.strptime(month_str, "%Y-%m-%d").date()
            except (TypeError, ValueError):
                return Response(
                    {"error": "Invalid month format. Use YYYY-MM-DD"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            try:
                payment_date = datetime.strptime(payment_date_str, "%Y-%m-%d").date() if payment_date_str else date.today()
            except (TypeError, ValueError):
                return Response(
                    {"error": "Invalid payment_date format. Use YYYY-MM-DD"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Calculate salary based on type
            try:
                calc_result = calculate_salary(
                    base_amount=base_amount,
                    salary_type=salary_type,
                    completed_students_count=completed_students_count,
                    percentage_ratio=percentage_ratio,
                    paid_amount=paid_amount
                )
            except ValueError as e:
                return Response(
                    {'error': str(e)},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Prepare data
            data_to_save = {
                "trainer": trainer.id,
                "salary_type": salary_type,
                "month": month,
                "payment_date": payment_date,
                "base_amount": base_amount,
                "total_amount": calc_result['total_amount'],
                "completed_students_count": completed_students_count if salary_type == "PERCENTAGE" else None,
                "salary_status": calc_result['salary_status'],
                "paid_amount": paid_amount,
                "due_amount": calc_result['due_amount'],
                "percentage_ratio": Decimal(str(percentage_ratio)) if salary_type == "PERCENTAGE" and percentage_ratio else None
            }

            serializer = TrainerSalarySerializer(data=data_to_save)
            if serializer.is_valid():
                with transaction.atomic():
                    serializer.save()
                logger.info(f"Salary record created for trainer {trainer_id} by admin {request.user.username}")
                return Response(
                    {'message': "Salary record created successfully.", 'salary': serializer.data},
                    status=status.HTTP_201_CREATED
                )
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        except Exception as e:
            logger.error(f"Error creating salary: {str(e)}")
            return Response(
                {'error': "Failed to create salary record"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


# ---------------- GET / PUT / DELETE BY ID ----------------
@api_view(['GET', 'PUT', 'DELETE'])
@permission_classes([IsAuthenticated])


# ==================== SALARY DETAIL CRUD ====================
@api_view(['GET', 'PUT', 'DELETE'])
@permission_classes([IsAuthenticated])
def trainer_salary_by_id(request, salary_id):
    """
    GET: Retrieve specific salary record
    PUT: Update salary record (admin only)
    DELETE: Delete salary record (admin only)
    """
    try:
        try:
            salary = TrainerSalary.objects.get(id=salary_id)
        except TrainerSalary.DoesNotExist:
            return Response(
                {'error': "Salary record not found"},
                status=status.HTTP_404_NOT_FOUND
            )

        # ==================== GET ====================
        if request.method == 'GET':
            # Trainers can only view their own records
            if request.user.role == 'trainer':
                try:
                    trainer = Trainer.objects.get(user=request.user)
                    if salary.trainer.id != trainer.id:
                        return Response(
                            {'error': "Permission denied"},
                            status=status.HTTP_403_FORBIDDEN
                        )
                except Trainer.DoesNotExist:
                    return Response(
                        {'error': "Trainer profile not found"},
                        status=status.HTTP_404_NOT_FOUND
                    )

            serializer = TrainerSalarySerializer(salary)
            return Response(
                {'message': "Salary retrieved successfully.", 'salary': serializer.data},
                status=status.HTTP_200_OK
            )

        # ==================== PUT ====================
        elif request.method == 'PUT':
            if request.user.role != 'admin':
                return Response(
                    {'error': "Only admin can update salary records"},
                    status=status.HTTP_403_FORBIDDEN
                )

            data = request.data
            trainer_id = data.get('trainer')
            salary_type = data.get('salary_type', salary.salary_type)
            month = data.get('month')
            base_amount = data.get('base_amount')
            completed_students_count = data.get('completed_students_count')
            paid_amount = data.get('paid_amount')
            percentage_ratio = data.get('percentage_ratio')
            payment_date_str = data.get('payment_date')

            # Update trainer if provided
            if trainer_id:
                try:
                    salary.trainer = Trainer.objects.get(id=trainer_id)
                except Trainer.DoesNotExist:
                    return Response(
                        {'error': "Trainer not found"},
                        status=status.HTTP_404_NOT_FOUND
                    )

            # Update month if provided
            if month:
                try:
                    salary.month = datetime.strptime(month, "%Y-%m-%d").date()
                except ValueError:
                    return Response(
                        {"error": "Invalid month format. Use YYYY-MM-DD"},
                        status=status.HTTP_400_BAD_REQUEST
                    )

            # Update payment_date if provided
            if payment_date_str:
                try:
                    salary.payment_date = datetime.strptime(payment_date_str, "%Y-%m-%d").date()
                except ValueError:
                    return Response(
                        {"error": "Invalid payment_date format. Use YYYY-MM-DD"},
                        status=status.HTTP_400_BAD_REQUEST
                    )

            # Update numeric fields
            if base_amount is not None:
                try:
                    base_amount = Decimal(str(base_amount))
                    if base_amount <= 0:
                        return Response(
                            {'error': "base_amount must be greater than zero"},
                            status=status.HTTP_400_BAD_REQUEST
                        )
                    salary.base_amount = base_amount
                except:
                    return Response(
                        {'error': "Invalid base_amount format"},
                        status=status.HTTP_400_BAD_REQUEST
                    )

            if paid_amount is not None:
                try:
                    salary.paid_amount = Decimal(str(paid_amount))
                except:
                    return Response(
                        {'error': "Invalid paid_amount format"},
                        status=status.HTTP_400_BAD_REQUEST
                    )

            # Recalculate salary if needed
            if salary_type == "PERCENTAGE":
                if not completed_students_count or not percentage_ratio:
                    return Response(
                        {'error': "completed_students_count and percentage_ratio required for PERCENTAGE salary"},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                salary.completed_students_count = int(completed_students_count)
                salary.percentage_ratio = Decimal(str(percentage_ratio))
            else:
                salary.completed_students_count = None
                salary.percentage_ratio = None

            salary.salary_type = salary_type

            # Recalculate totals
            try:
                calc_result = calculate_salary(
                    base_amount=salary.base_amount,
                    salary_type=salary_type,
                    completed_students_count=salary.completed_students_count,
                    percentage_ratio=salary.percentage_ratio,
                    paid_amount=salary.paid_amount
                )
                salary.total_amount = calc_result['total_amount']
                salary.due_amount = calc_result['due_amount']
                salary.salary_status = calc_result['salary_status']
            except ValueError as e:
                return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)

            with transaction.atomic():
                salary.save()
            logger.info(f"Salary record {salary_id} updated by admin {request.user.username}")

            return Response(
                {'message': "Salary updated successfully.", 'salary': TrainerSalarySerializer(salary).data},
                status=status.HTTP_200_OK
            )

        # ==================== DELETE ====================
        elif request.method == 'DELETE':
            if request.user.role != 'admin':
                return Response(
                    {'error': "Only admin can delete salary records"},
                    status=status.HTTP_403_FORBIDDEN
                )

            with transaction.atomic():
                salary.delete()
            logger.info(f"Salary record {salary_id} deleted by admin {request.user.username}")

            return Response(
                {'message': "Salary deleted successfully."},
                status=status.HTTP_200_OK
            )

    except Exception as e:
        logger.error(f"Error processing salary: {str(e)}")
        return Response(
            {'error': "Failed to process salary record"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


# ==================== SALARY STATISTICS ====================
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def salary_statistics(request):
    """
    Get salary statistics (admin only).
    Returns: total paid, pending amount, average salary, etc.
    """
    try:
        if request.user.role != 'admin':
            return Response(
                {'error': "Only admin can access salary statistics"},
                status=status.HTTP_403_FORBIDDEN
            )

        trainer_id = request.query_params.get('trainer_id')
        month_filter = request.query_params.get('month')  # Format: YYYY-MM

        query = TrainerSalary.objects.all()

        if trainer_id:
            query = query.filter(trainer_id=trainer_id)

        if month_filter:
            try:
                month_date = datetime.strptime(month_filter, "%Y-%m").date()
                query = query.filter(month__year=month_date.year, month__month=month_date.month)
            except ValueError:
                return Response(
                    {"error": "Invalid month format. Use YYYY-MM"},
                    status=status.HTTP_400_BAD_REQUEST
                )

        total_base = query.aggregate(Sum('base_amount'))['base_amount__sum'] or Decimal('0.00')
        total_paid = query.filter(salary_status='paid').aggregate(Sum('total_amount'))['total_amount__sum'] or Decimal('0.00')
        total_pending = query.filter(salary_status='pending').aggregate(Sum('due_amount'))['due_amount__sum'] or Decimal('0.00')
        total_records = query.count()

        avg_salary = (query.aggregate(Sum('total_amount'))['total_amount__sum'] or Decimal('0.00')) / total_records if total_records > 0 else Decimal('0.00')

        return Response(
            {
                'message': "Salary statistics retrieved successfully.",
                'statistics': {
                    'total_base_amount': float(total_base),
                    'total_paid_amount': float(total_paid),
                    'total_pending_amount': float(total_pending),
                    'average_salary': float(avg_salary),
                    'total_records': total_records
                }
            },
            status=status.HTTP_200_OK
        )

    except Exception as e:
        logger.error(f"Error retrieving salary statistics: {str(e)}")
        return Response(
            {'error': "Failed to retrieve statistics"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )
