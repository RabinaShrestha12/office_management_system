"""
Admin utilities for bulk operations and management.
Provides utilities for bulk user creation, salary processing, and reports.
"""
from django.contrib.auth import get_user_model
from django.db.models import Sum, Count, Q
from decimal import Decimal
from datetime import datetime

User = get_user_model()


def bulk_create_users(users_data):
    """
    Bulk create users from a list of dictionaries.
    
    Args:
        users_data (list): List of dicts with user information
        
    Returns:
        tuple: (created_count, failed_count, errors)
    """
    created_count = 0
    failed_count = 0
    errors = []
    
    for user_data in users_data:
        try:
            user = User.objects.create_user(
                username=user_data['username'],
                email=user_data['email'],
                password=user_data['password'],
                phone=user_data.get('phone'),
                address=user_data.get('address'),
                role=user_data.get('role', 'student')
            )
            created_count += 1
        except Exception as e:
            failed_count += 1
            errors.append({'username': user_data.get('username'), 'error': str(e)})
    
    return created_count, failed_count, errors


def generate_salary_report(start_date, end_date, trainer_id=None):
    """
    Generate salary report for a date range.
    
    Args:
        start_date: Start date for report
        end_date: End date for report
        trainer_id: Optional trainer filter
        
    Returns:
        dict: Report data with statistics
    """
    from .models import TrainerSalary
    
    query = TrainerSalary.objects.filter(month__gte=start_date, month__lte=end_date)
    
    if trainer_id:
        query = query.filter(trainer_id=trainer_id)
    
    report = {
        'period': {
            'start': start_date.isoformat(),
            'end': end_date.isoformat()
        },
        'statistics': {
            'total_records': query.count(),
            'total_paid': float(query.filter(salary_status='paid').aggregate(Sum('total_amount'))['total_amount__sum'] or 0),
            'total_pending': float(query.filter(salary_status='pending').aggregate(Sum('due_amount'))['due_amount__sum'] or 0),
            'total_trainers': query.values('trainer').distinct().count(),
            'average_salary': float((query.aggregate(Sum('total_amount'))['total_amount__sum'] or 0) / max(query.count(), 1))
        }
    }
    
    return report


def get_user_statistics():
    """
    Get user statistics across the system.
    
    Returns:
        dict: User count and distribution
    """
    return {
        'total_users': User.objects.count(),
        'admins': User.objects.filter(role='admin').count(),
        'trainers': User.objects.filter(role='trainer').count(),
        'students': User.objects.filter(role='student').count(),
        'active_users': User.objects.filter(is_active=True).count(),
        'inactive_users': User.objects.filter(is_active=False).count()
    }
