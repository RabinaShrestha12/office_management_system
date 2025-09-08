"""
API Documentation and Endpoint Reference
========================================

Office Management System - Complete API Reference

## Authentication Endpoints

### Admin Registration
POST /api/register/
- Register a new admin account (only one admin allowed)
- Required fields: username, email, password, phone, address
- Password must be strong (min 8 chars, uppercase, lowercase, digit, special char)

### Admin Login
POST /api/login/
- Login as admin
- Required fields: email, password
- Returns: access token, refresh token, user details

### User Registration (Admin Only)
POST /api/register-user/
- Register new trainer or student
- Required fields: username, email, password, phone, address, role
- Requires admin authentication

### User Login
POST /api/login-user/
- Login as trainer or student
- Required fields: email, password
- Returns: access token, refresh token, user details

### Password Management
POST /api/forgotpassword/
- Request password reset token
- Required fields: email

POST /api/resetpassword/
- Reset password using token
- Required fields: reset_token, new_password, confirm_password

POST /api/change-password/
- Change password for authenticated user
- Required fields: old_password, new_password, confirm_password
- Requires authentication

## User Management Endpoints

### List All Users
GET /api/list/
- Get list of all trainers and students
- Query params: role (optional, filter by role)
- Admin only

### User Details
GET /api/user/<id>/
- Get specific user details
- Admin only

PUT /api/user/<id>/
- Update user information
- Admin only
- Updateable fields: username, email, first_name, last_name, phone, address

DELETE /api/user/<id>/
- Delete user account
- Admin only

## Salary Management Endpoints

### List Salaries
GET /api/salary/
- Get salary records
- Trainers see their own, admins see all
- Query params: trainer_id (optional, admin only)

POST /api/salary/
- Create new salary record
- Admin only
- Required fields: trainer, salary_type, month, base_amount, payment_date
- For PERCENTAGE type: completed_students_count, percentage_ratio

### Salary Details
GET /api/salary/<id>/
- Get specific salary record
- Trainers see their own only

PUT /api/salary/<id>/
- Update salary record
- Admin only

DELETE /api/salary/<id>/
- Delete salary record
- Admin only

### Salary Statistics
GET /api/salary/statistics/
- Get salary statistics and aggregations
- Admin only
- Query params: trainer_id (optional), month (optional, format: YYYY-MM)
- Returns: total_base_amount, total_paid_amount, total_pending_amount, average_salary

## Certificate Endpoints

### List Certificates
GET /api/certificate/
- Get certificates
- Admins see all, others see their own
- Ordering: by joined_date (descending)

POST /api/certificate/
- Create new certificate
- Admin only
- Required fields: name, company, role_field, joined_date, end_date, working_days

### Generate Certificate PDF
GET /api/certificate/<id>/
- Download certificate as PDF
- Returns: PDF file

## Request/Response Format

### Success Response (200-201)
{
    "message": "Success message",
    "data": { ... }
}

### Error Response (400-500)
{
    "error": "Error message"
}

## Authentication
All endpoints except registration and login require JWT authentication.
Include header: Authorization: Bearer <access_token>

## Rate Limiting
Currently not implemented. Consider implementing for production.

## Pagination
Currently not implemented. Consider implementing for large datasets.

## Versioning
Current API version: v1 (implicit)

## CORS
Configure in settings for cross-origin requests.
"""

# This file is for documentation purposes only
