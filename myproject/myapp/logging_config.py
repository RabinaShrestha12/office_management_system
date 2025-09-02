"""
Logging configuration for the Office Management System.
Centralized logging setup for all modules.
"""
import logging
import logging.handlers
from django.conf import settings

# Configure logging
def setup_logging():
    """
    Setup application-wide logging configuration.
    Creates logs for authentication, salary, and certificate operations.
    """
    log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    
    # Root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)
    
    # Create handlers
    if hasattr(settings, 'LOG_FILE_PATH'):
        file_handler = logging.FileHandler(settings.LOG_FILE_PATH)
        file_handler.setLevel(logging.INFO)
        formatter = logging.Formatter(log_format)
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)
    
    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    formatter = logging.Formatter(log_format)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)
    
    return root_logger


# Get logger for specific module
def get_logger(module_name):
    """
    Get logger for specific module.
    
    Args:
        module_name: Name of the module (e.g., 'auth', 'salary')
        
    Returns:
        Logger instance
    """
    return logging.getLogger(f'office_management.{module_name}')
