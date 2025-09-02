"""
Exception handlers and error responses for the API.
Provides consistent error formatting across all endpoints.
"""
from rest_framework.response import Response
from rest_framework import status
import logging

logger = logging.getLogger(__name__)


class APIError(Exception):
    """Base exception for API errors."""
    def __init__(self, message, status_code=status.HTTP_400_BAD_REQUEST):
        self.message = message
        self.status_code = status_code
        super().__init__(self.message)


class AuthenticationError(APIError):
    """Raised when authentication fails."""
    def __init__(self, message="Authentication failed"):
        super().__init__(message, status.HTTP_401_UNAUTHORIZED)


class PermissionError(APIError):
    """Raised when user lacks required permissions."""
    def __init__(self, message="Permission denied"):
        super().__init__(message, status.HTTP_403_FORBIDDEN)


class NotFoundError(APIError):
    """Raised when resource is not found."""
    def __init__(self, message="Resource not found"):
        super().__init__(message, status.HTTP_404_NOT_FOUND)


class ValidationError(APIError):
    """Raised when validation fails."""
    def __init__(self, message="Validation error"):
        super().__init__(message, status.HTTP_400_BAD_REQUEST)


def handle_api_error(exc):
    """
    Handle API exceptions and return formatted response.
    
    Args:
        exc: Exception instance
        
    Returns:
        Response: Formatted error response
    """
    if isinstance(exc, APIError):
        logger.error(f"{exc.__class__.__name__}: {exc.message}")
        return Response(
            {'error': exc.message},
            status=exc.status_code
        )
    
    # Generic error handler
    logger.error(f"Unhandled exception: {str(exc)}")
    return Response(
        {'error': "An unexpected error occurred. Please try again later."},
        status=status.HTTP_500_INTERNAL_SERVER_ERROR
    )


def success_response(message, data=None, status_code=status.HTTP_200_OK):
    """
    Create a standardized success response.
    
    Args:
        message: Success message
        data: Response data (optional)
        status_code: HTTP status code
        
    Returns:
        Response: Formatted success response
    """
    response_data = {'message': message}
    if data:
        response_data.update(data)
    return Response(response_data, status=status_code)


def error_response(error_message, status_code=status.HTTP_400_BAD_REQUEST):
    """
    Create a standardized error response.
    
    Args:
        error_message: Error message
        status_code: HTTP status code
        
    Returns:
        Response: Formatted error response
    """
    return Response(
        {'error': error_message},
        status=status_code
    )
