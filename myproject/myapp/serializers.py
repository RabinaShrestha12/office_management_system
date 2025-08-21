from rest_framework import serializers
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from decimal import Decimal
from .models import Trainer, TrainerSalary, ClassSchedule, Certificate, Student, Course, Enrollment

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    """
    Serializer for User model with read-only fields for security.
    """
    class Meta:
        model = User
        fields = [
            'id', 'username', 'first_name', 'last_name', 'email',
            'role', 'address', 'phone', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def validate_email(self, value):
        """Ensure email is unique"""
        if User.objects.filter(email=value).exclude(pk=self.instance.pk if self.instance else None).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return value


class UserRegistrationSerializer(serializers.ModelSerializer):
    """
    Serializer for user registration with password validation.
    """
    password = serializers.CharField(write_only=True, min_length=8)
    confirm_password = serializers.CharField(write_only=True, min_length=8)

    class Meta:
        model = User
        fields = ['username', 'email', 'password', 'confirm_password', 'first_name', 'last_name', 'phone', 'address', 'role']

    def validate(self, data):
        """Validate that passwords match"""
        if data['password'] != data['confirm_password']:
            raise serializers.ValidationError({'password': "Passwords do not match."})
        return data

    def create(self, validated_data):
        """Create user with validated password"""
        validated_data.pop('confirm_password', None)
        user = User.objects.create_user(**validated_data)
        return user


class TrainerSerializer(serializers.ModelSerializer):
    """
    Serializer for Trainer model with nested user information.
    """
    user_details = UserSerializer(source='user', read_only=True)

    class Meta:
        model = Trainer
        fields = [
            'id', 'trainer_type', 'salary_method', 'salary_amount',
            'user', 'user_details', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def validate_salary_amount(self, value):
        """Ensure salary amount is positive"""
        if value <= 0:
            raise serializers.ValidationError("Salary amount must be greater than zero.")
        return value


class TrainerSalarySerializer(serializers.ModelSerializer):
    """
    Serializer for TrainerSalary model with automatic calculations.
    """
    trainer_name = serializers.CharField(source='trainer.user.get_full_name', read_only=True)

    class Meta:
        model = TrainerSalary
        fields = [
            'id', 'trainer', 'trainer_name', 'month', 'base_amount',
            'total_amount', 'completed_students_count', 'salary_status',
            'salary_type', 'payment_date', 'due_amount', 'paid_amount',
            'percentage_ratio', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'total_amount', 'due_amount', 'created_at', 'updated_at']

    def validate_base_amount(self, value):
        """Ensure base amount is positive"""
        if value <= 0:
            raise serializers.ValidationError("Base amount must be greater than zero.")
        return value

    def validate(self, data):
        """Validate salary data based on salary type"""
        salary_type = data.get('salary_type')
        
        if salary_type == 'PERCENTAGE':
            if not data.get('completed_students_count'):
                raise serializers.ValidationError({'completed_students_count': "Required for PERCENTAGE salary type."})
            if not data.get('percentage_ratio'):
                raise serializers.ValidationError({'percentage_ratio': "Required for PERCENTAGE salary type."})
        
        return data


class StudentSerializer(serializers.ModelSerializer):
    """
    Serializer for Student model with user details.
    """
    user_details = UserSerializer(source='user', read_only=True)

    class Meta:
        model = Student
        fields = [
            'id', 'student_type', 'enrollment_date', 'join_date',
            'end_date', 'user', 'user_details', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class ClassScheduleSerializer(serializers.ModelSerializer):
    """
    Serializer for ClassSchedule model with related information.
    """
    student_name = serializers.CharField(source='student.user.get_full_name', read_only=True)
    trainer_name = serializers.CharField(source='trainer.user.get_full_name', read_only=True)
    course_title = serializers.CharField(source='course.title', read_only=True)

    class Meta:
        model = ClassSchedule
        fields = [
            'id', 'shift_type', 'shift_time', 'student', 'student_name',
            'course', 'course_title', 'trainer', 'trainer_name'
        ]
        read_only_fields = ['id']


class CertificateSerializer(serializers.ModelSerializer):
    """
    Serializer for Certificate model with validation.
    """
    class Meta:
        model = Certificate
        fields = [
            'id', 'name', 'company', 'role_field', 'joined_date',
            'end_date', 'working_days', 'supervisor_signature'
        ]
        read_only_fields = ['id']

    def validate(self, data):
        """Validate certificate dates"""
        if data['end_date'] <= data['joined_date']:
            raise serializers.ValidationError("End date must be after joined date.")
        return data