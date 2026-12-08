import uuid

from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from rest_framework import serializers

from .models import AppUserProfile


User = get_user_model()


class RegistrationSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
        min_length=8,
        max_length=128,
    )
    first_name = serializers.CharField(
        max_length=150,
        required=False,
        allow_blank=True,
    )
    last_name = serializers.CharField(
        max_length=150,
        required=False,
        allow_blank=True,
    )

    def validate_email(self, value):
        email = value.strip().lower()

        if User.objects.filter(email__iexact=email).exists():
            raise serializers.ValidationError(
                "Пользователь с таким email уже существует."
            )

        if AppUserProfile.objects.filter(email__iexact=email).exists():
            raise serializers.ValidationError(
                "Пользователь с таким email уже существует."
            )

        return email

    def validate(self, attrs):
        candidate = User(
            email=attrs["email"],
            first_name=attrs.get("first_name", ""),
            last_name=attrs.get("last_name", ""),
        )
        validate_password(attrs["password"], user=candidate)
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        email = validated_data["email"]

        user = User(
            username=f"app_{uuid.uuid4().hex}",
            email=email,
            first_name=validated_data.get("first_name", "").strip(),
            last_name=validated_data.get("last_name", "").strip(),
            is_active=True,
            is_staff=False,
            is_superuser=False,
        )
        user.set_password(validated_data["password"])
        user.save()

        AppUserProfile.objects.create(
            user=user,
            email=email,
        )

        return user


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
        max_length=128,
    )

    default_error_messages = {
        "invalid_credentials": "Неверный email или пароль.",
    }

    def validate(self, attrs):
        email = attrs["email"].strip().lower()
        password = attrs["password"]

        user_record = User.objects.filter(email__iexact=email).first()
        user = None

        if user_record is not None:
            user = authenticate(
                request=self.context.get("request"),
                username=user_record.get_username(),
                password=password,
            )

        if user is None:
            raise serializers.ValidationError(
                self.error_messages["invalid_credentials"],
                code="invalid_credentials",
            )

        attrs["user"] = user
        return attrs
