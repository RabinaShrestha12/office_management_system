from django.urls import path
from .view.auth_views import (
    list_all_users, login_admin, register_admin, register_user, user_detail_crud,
    login_user, forgot_password, reset_password, change_password
)
from .view.salary_views import trainer_salaries, trainer_salary_by_id, salary_statistics
from .view.trainer_views import create_trainer_profile, trainer_detail_by_id
from .view.certificate_views import generate_certificate, certificates


urlpatterns = [
    # ==================== AUTHENTICATION ====================
    path('login/', login_admin, name='admin-login'),
    path('register/', register_admin, name='admin-register'),
    path('login-user/', login_user, name='user-login'),
    path('register-user/', register_user, name='user-register'),
    path('change-password/', change_password, name='change-password'),
    path('forgotpassword/', forgot_password, name='forgot-password'),
    path('resetpassword/', reset_password, name='reset-password'),
    
    # ==================== USER MANAGEMENT ====================
    path('list/', list_all_users, name='list-users'),
    path('user/<int:user_id>/', user_detail_crud, name='user-detail'),
    
    # ==================== TRAINER ====================
    path('trainer/', create_trainer_profile, name='create-trainer'),
    path('trainer/<int:trainer_id>/', trainer_detail_by_id, name='trainer-detail'),
    
    # ==================== SALARY ====================
    path('salary/', trainer_salaries, name='salary-list-create'),
    path('salary/<int:salary_id>/', trainer_salary_by_id, name='salary-detail'),
    path('salary/statistics/', salary_statistics, name='salary-statistics'),
    
    # ==================== CERTIFICATE ====================
    path('certificate/', certificates, name='certificate-list-create'),
    path('certificate/<int:cert_id>/', generate_certificate, name='certificate-generate'),
]