from django.contrib.auth import get_user_model
from django.contrib.auth import password_validation
from rest_framework import serializers
from django.utils.translation import gettext_lazy as _

User = get_user_model()


class RegisterSerializer(serializers.ModelSerializer):
    """Регистрация нового пользователя. Вход выполняется по email; ник, имя и фамилия обязательны."""
    password = serializers.CharField(write_only=True)
    password_confirm = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name', 'password', 'password_confirm']
        read_only_fields = ['id']

    def validate_password(self, value):
        user = User(
            email=self.initial_data.get('email'),
            username=self.initial_data.get('username'),
            first_name=self.initial_data.get('first_name'),
            last_name=self.initial_data.get('last_name'),
        )
        password_validation.validate_password(value, user=user)
        return value

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError(_('A user with this email already exists.'))
        return value

    def validate_username(self, value):
        value = value.strip()
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError(_('A user with this username already exists.'))
        return value

    def validate(self, attrs):
        if attrs['password'] != attrs['password_confirm']:
            raise serializers.ValidationError({'password_confirm': _('Passwords do not match.')})
        return attrs

    def create(self, validated_data):
        validated_data.pop('password_confirm')
        return User.objects.create_user(**validated_data)


class UserSerializer(serializers.ModelSerializer):
    """Профиль текущего пользователя. Email изменить нельзя."""
    class Meta:
        model = User
        fields = ['id','username', 'email', 'first_name', 'last_name']
        read_only_fields = ['id', 'email']

    def validate_username(self, value):
        value = value.strip()
        exists = (
            User.objects
            .filter(username__iexact=value)
            .exclude(pk=self.instance.pk)
            .exists()
        )
        if exists:
            raise serializers.ValidationError(_('A user with this username already exists.'))
        return value
