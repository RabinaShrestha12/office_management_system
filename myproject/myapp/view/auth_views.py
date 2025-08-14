"""
Authentication views for the Office Management System.
Handles admin/user registration, login, password management, and user management.
"""
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import authenticate, get_user_model
from django.utils.crypto import get_random_string
from django.core.cache import cache
from django.contrib.auth.hashers import make_password
from django.core.exceptions import ValidationError
from django.db import transaction
import logging

from ..utils.validators import validate_password_strength, validate_email_format, validate_phone_number
from ..serializers import UserSerializer, UserRegistrationSerializer

logger = logging.getLogger(__name__)
User = get_user_model()


def get_tokens_for_user(user):
    """
    Generate JWT tokens for authenticated user.
    
    Args:
        user: User instance
        
    Returns:
        dict: Contains refresh and access tokens
    """
    refresh = RefreshToken.for_user(user)
    return {
        'refresh': str(refresh),
        'access': str(refresh.access_token)
    }


# ==================== ADMIN REGISTRATION ====================
@api_view(['POST'])
@permission_classes([AllowAny])
def register_admin(request):
    """
    Register a new admin account (only one admin allowed).
    
    Expected fields:
    - username (str): Unique username
    - email (str): Valid email address
    - password (str): Strong password (min 8 chars, uppercase, lowercase, digit, special char)
    - phone (int): 10-digit phone number
    - address (str): Physical address
    """
    try:
        # Check if admin already exists
        if User.objects.filter(role='admin').exists():
            return Response(
                {'error': "Admin account already exists. Please contact system administrator."},
                status=status.HTTP_403_FORBIDDEN
            )

        data = request.data
        username = data.get('username', '').strip()
        email = data.get('email', '').strip()
        password = data.get('password', '')
        phone = data.get('phone')
        address = data.get('address', '').strip()

        # Validation
        if not all([username, email, password, phone, address]):
            return Response(
                {'error': "All fields (username, email, password, phone, address) are required."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Validate email format
        try:
            validate_email_format(email)
        except ValidationError as e:
            return Response({'error': str(e.message)}, status=status.HTTP_400_BAD_REQUEST)

        # Validate phone number
        try:
            validate_phone_number(phone)
        except ValidationError as e:
            return Response({'error': str(e.message)}, status=status.HTTP_400_BAD_REQUEST)

        # Validate password strength
        try:
            validate_password_strength(password)
        except ValidationError as e:
            return Response({'error': str(e.message)}, status=status.HTTP_400_BAD_REQUEST)

        # Check if username or email already exists
        if User.objects.filter(username=username).exists():
            return Response(
                {'error': "Username already exists."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if User.objects.filter(email=email).exists():
            return Response(
                {'error': "Email already registered."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Create admin user
        with transaction.atomic():
            user = User.objects.create_user(
                username=username,
                email=email,
                password=password,
                phone=phone,
                address=address,
                role='admin'
            )
            logger.info(f"Admin account created: {username}")

        return Response(
            {'message': "Admin registered successfully. Please login to continue."},
            status=status.HTTP_201_CREATED
        )

    except Exception as e:
        logger.error(f"Admin registration error: {str(e)}")
        return Response(
            {'error': "Failed to register admin."},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


# ==================== ADMIN LOGIN ====================
@api_view(['POST'])
@permission_classes([AllowAny])
def login_admin(request):
    """
    Admin login endpoint.
    
    Expected fields:
    - email (str): Admin email
    - password (str): Admin password
    """
    try:
        email = request.data.get('email', '').strip()
        password = request.data.get('password', '')

        if not email or not password:
            return Response(
                {'error': "Email and password are required."},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            logger.warning(f"Login attempt with non-existent email: {email}")
            return Response(
                {'error': "Invalid email or password."},
                status=status.HTTP_401_UNAUTHORIZED
            )

        if user.role != 'admin':
            return Response(
                {'error': "This login is only for admin accounts."},
                status=status.HTTP_403_FORBIDDEN
            )

        user_auth = authenticate(username=user.username, password=password)
        if user_auth is not None:
            tokens = get_tokens_for_user(user_auth)
            logger.info(f"Admin login successful: {email}")
            return Response(
                {
                    'message': "Admin login successful.",
                    'tokens': tokens,
                    'user': {
                        'id': user_auth.id,
                        'username': user_auth.username,
                        'email': user_auth.email,
                        'role': user_auth.role
                    }
                },
                status=status.HTTP_200_OK
            )
        else:
            logger.warning(f"Failed login attempt for admin: {email}")
            return Response(
                {'error': "Invalid email or password."},
                status=status.HTTP_401_UNAUTHORIZED
            )

    except Exception as e:
        logger.error(f"Admin login error: {str(e)}")
        return Response(
            {'error': "Login failed. Please try again later."},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

#  ==================== REGISTER TRAINER/STUDENT ====================
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def register_user(request):
    """
    Register a new trainer or student (Admin only).
    
    Expected fields:
    - username (str): Unique username
    - email (str): Valid email address
    - password (str): Strong password
    - phone (int): 10-digit phone number
    - address (str): Physical address
    - role (str): 'student' or 'trainer'
    """
    try:
        # Check admin privileges
        if not hasattr(request.user, 'role') or request.user.role != 'admin':
            return Response(
                {'error': "Only admin can register new users."},
                status=status.HTTP_403_FORBIDDEN
            )

        data = request.data
        username = data.get('username', '').strip()
        email = data.get('email', '').strip()
        password = data.get('password', '')
        phone = data.get('phone')
        address = data.get('address', '').strip()
        role = data.get('role', '').lower()

        # Validation
        VALID_ROLES = ['student', 'trainer']
        if role not in VALID_ROLES:
            return Response(
                {'error': f"Invalid role. Allowed roles: {', '.join(VALID_ROLES)}."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if not all([username, email, password, phone, address]):
            return Response(
                {'error': "All fields are required (username, email, password, phone, address)."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Validate email format
        try:
            validate_email_format(email)
        except ValidationError as e:
            return Response({'error': str(e.message)}, status=status.HTTP_400_BAD_REQUEST)

        # Validate phone number
        try:
            validate_phone_number(phone)
        except ValidationError as e:
            return Response({'error': str(e.message)}, status=status.HTTP_400_BAD_REQUEST)

        # Validate password strength
        try:
            validate_password_strength(password)
        except ValidationError as e:
            return Response({'error': str(e.message)}, status=status.HTTP_400_BAD_REQUEST)

        # Check uniqueness
        if User.objects.filter(username=username).exists():
            return Response(
                {'error': "Username already exists."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if User.objects.filter(email=email).exists():
            return Response(
                {'error': "Email already registered."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Create user
        with transaction.atomic():
            user = User.objects.create_user(
                username=username,
                email=email,
                password=password,
                phone=phone,
                address=address,
                role=role
            )
            logger.info(f"New {role} registered: {username} by admin {request.user.username}")

        return Response(
            {'message': f"{role.capitalize()} registered successfully."},
            status=status.HTTP_201_CREATED
        )

    except Exception as e:
        logger.error(f"User registration error: {str(e)}")
        return Response(
            {'error': "Failed to register user."},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


# ==================== LOGIN FOR TRAINER/STUDENT ====================
@api_view(['POST'])
@permission_classes([AllowAny])
def login_user(request):
    """
    Login endpoint for students and trainers.
    
    Expected fields:
    - email (str): User email
    - password (str): User password
    """
    try:
        email = request.data.get('email', '').strip()
        password = request.data.get('password', '')

        if not email or not password:
            return Response(
                {'error': "Email and password are required."},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            logger.warning(f"Login attempt with non-existent email: {email}")
            return Response(
                {'error': "Invalid email or password."},
                status=status.HTTP_401_UNAUTHORIZED
            )

        if user.role not in ['student', 'trainer']:
            return Response(
                {'error': "This login is only for students or trainers."},
                status=status.HTTP_403_FORBIDDEN
            )

        user_auth = authenticate(username=user.username, password=password)
        if user_auth is not None:
            tokens = get_tokens_for_user(user_auth)
            logger.info(f"User login successful: {email} (role: {user.role})")
            return Response(
                {
                    'message': "Login successful.",
                    'tokens': tokens,
                    'user': {
                        'id': user_auth.id,
                        'username': user_auth.username,
                        'email': user_auth.email,
                        'role': user_auth.role
                    }
                },
                status=status.HTTP_200_OK
            )
        else:
            logger.warning(f"Failed login attempt for: {email}")
            return Response(
                {'error': "Invalid email or password."},
                status=status.HTTP_401_UNAUTHORIZED
            )

    except Exception as e:
        logger.error(f"User login error: {str(e)}")
        return Response(
            {'error': "Login failed. Please try again later."},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

# ==================== LIST ALL USERS ====================
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def list_all_users(request):
    """
    Get list of all trainers and students (Admin only).
    """
    try:
        if request.user.role != 'admin':
            return Response(
                {'error': "Only admin can access this resource."},
                status=status.HTTP_403_FORBIDDEN
            )

        role_filter = request.query_params.get('role')
        
        query = User.objects.filter(role__in=['trainer', 'student'])
        if role_filter and role_filter in ['trainer', 'student']:
            query = query.filter(role=role_filter)

        serializer = UserSerializer(query, many=True)
        return Response(
            {
                'message': "Users retrieved successfully.",
                'count': query.count(),
                'users': serializer.data
            },
            status=status.HTTP_200_OK
        )

    except Exception as e:
        logger.error(f"Error listing users: {str(e)}")
        return Response(
            {'error': "Failed to retrieve users."},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


# ==================== USER DETAIL CRUD ====================
@api_view(['GET', 'PUT', 'DELETE'])
@permission_classes([IsAuthenticated])
def user_detail_crud(request, user_id):
    """
    Get, update, or delete a user (Admin only).
    """
    try:
        if request.user.role != 'admin':
            return Response(
                {'error': "Only admin can perform this action."},
                status=status.HTTP_403_FORBIDDEN
            )

        try:
            user = User.objects.get(id=user_id, role__in=['trainer', 'student'])
        except User.DoesNotExist:
            return Response(
                {'error': "User not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        if request.method == 'GET':
            serializer = UserSerializer(user)
            return Response(
                {'message': "User retrieved successfully.", 'user': serializer.data},
                status=status.HTTP_200_OK
            )

        elif request.method == 'PUT':
            data = request.data
            
            # Update allowed fields
            if 'username' in data:
                if User.objects.filter(username=data['username']).exclude(id=user_id).exists():
                    return Response(
                        {'error': "Username already taken."},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                user.username = data['username']

            if 'email' in data:
                if User.objects.filter(email=data['email']).exclude(id=user_id).exists():
                    return Response(
                        {'error': "Email already registered."},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                user.email = data['email']

            if 'first_name' in data:
                user.first_name = data['first_name']

            if 'last_name' in data:
                user.last_name = data['last_name']

            if 'phone' in data:
                try:
                    validate_phone_number(data['phone'])
                    user.phone = data['phone']
                except ValidationError as e:
                    return Response({'error': str(e.message)}, status=status.HTTP_400_BAD_REQUEST)

            if 'address' in data:
                user.address = data['address']

            user.save()
            logger.info(f"User updated: {user.username} by admin {request.user.username}")

            return Response(
                {'message': "User updated successfully.", 'user': UserSerializer(user).data},
                status=status.HTTP_200_OK
            )

        elif request.method == 'DELETE':
            username = user.username
            user.delete()
            logger.info(f"User deleted: {username} by admin {request.user.username}")

            return Response(
                {'message': "User deleted successfully."},
                status=status.HTTP_200_OK
            )

    except Exception as e:
        logger.error(f"User CRUD error: {str(e)}")
        return Response(
            {'error': "Operation failed. Please try again."},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

# ==================== PASSWORD MANAGEMENT ====================
@api_view(['POST'])
@permission_classes([AllowAny])
def forgot_password(request):
    """
    Request a password reset token.
    
    Expected fields:
    - email (str): User email
    
    Returns: Reset token valid for 1 hour
    """
    try:
        email = request.data.get('email', '').strip()
        
        if not email:
            return Response(
                {'error': "Email is required."},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            # Don't reveal if email exists for security
            return Response(
                {'message': "If an account exists with this email, a password reset link will be sent."},
                status=status.HTTP_200_OK
            )

        # Generate reset token
        reset_token = get_random_string(32)
        cache_key = f"password_reset_{reset_token}"
        cache.set(cache_key, user.id, timeout=3600)  # 1 hour

        logger.info(f"Password reset requested for: {email}")

        # In production, send email with reset link
        return Response(
            {
                'message': "Password reset token generated.",
                'reset_token': reset_token,
                'note': "In production, this token would be sent via email."
            },
            status=status.HTTP_200_OK
        )

    except Exception as e:
        logger.error(f"Forgot password error: {str(e)}")
        return Response(
            {'error': "Failed to process password reset request."},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['POST'])
@permission_classes([AllowAny])
def reset_password(request):
    """
    Reset password using reset token.
    
    Expected fields:
    - reset_token (str): Token from forgot_password endpoint
    - new_password (str): New strong password
    - confirm_password (str): Confirm new password
    """
    try:
        reset_token = request.data.get('reset_token', '').strip()
        new_password = request.data.get('new_password', '')
        confirm_password = request.data.get('confirm_password', '')

        if not all([reset_token, new_password, confirm_password]):
            return Response(
                {'error': "Reset token, new password, and confirm password are required."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if new_password != confirm_password:
            return Response(
                {'error': "Passwords do not match."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Validate password strength
        try:
            validate_password_strength(new_password)
        except ValidationError as e:
            return Response({'error': str(e.message)}, status=status.HTTP_400_BAD_REQUEST)

        # Verify reset token
        cache_key = f"password_reset_{reset_token}"
        user_id = cache.get(cache_key)

        if not user_id:
            return Response(
                {'error': "Invalid or expired reset token."},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return Response(
                {'error': "User not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        # Update password
        with transaction.atomic():
            user.set_password(new_password)
            user.save()
            cache.delete(cache_key)  # Invalidate token

        logger.info(f"Password reset successful for: {user.email}")

        return Response(
            {'message': "Password reset successful. Please login with your new password."},
            status=status.HTTP_200_OK
        )

    except Exception as e:
        logger.error(f"Password reset error: {str(e)}")
        return Response(
            {'error': "Failed to reset password."},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def change_password(request):
    """
    Change password for logged-in user.
    
    Expected fields:
    - old_password (str): Current password
    - new_password (str): New password
    - confirm_password (str): Confirm new password
    """
    try:
        old_password = request.data.get('old_password', '')
        new_password = request.data.get('new_password', '')
        confirm_password = request.data.get('confirm_password', '')

        if not all([old_password, new_password, confirm_password]):
            return Response(
                {'error': "All password fields are required."},
                status=status.HTTP_400_BAD_REQUEST
            )

        user = request.user

        # Verify old password
        if not user.check_password(old_password):
            return Response(
                {'error': "Current password is incorrect."},
                status=status.HTTP_401_UNAUTHORIZED
            )

        if new_password != confirm_password:
            return Response(
                {'error': "New passwords do not match."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Validate new password strength
        try:
            validate_password_strength(new_password)
        except ValidationError as e:
            return Response({'error': str(e.message)}, status=status.HTTP_400_BAD_REQUEST)

        # Update password
        with transaction.atomic():
            user.set_password(new_password)
            user.save()

        logger.info(f"Password changed for user: {user.username}")

        return Response(
            {'message': "Password changed successfully."},
            status=status.HTTP_200_OK
        )

    except Exception as e:
        logger.error(f"Change password error: {str(e)}")
        return Response(
            {'error': "Failed to change password."},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )
