from django.db import transaction
from knox.models import AuthToken
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .api_serializers import LoginSerializer, RegistrationSerializer


def build_user_data(user):
    profile = getattr(user, "app_profile", None)

    return {
        "id": user.pk,
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "phone": profile.phone if profile else "",
        "is_staff": user.is_staff,
        "is_superuser": user.is_superuser,
    }


class RegisterView(APIView):
    """Регистрация обычного пользователя Android-приложения."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        with transaction.atomic():
            user = serializer.save()
            _, token = AuthToken.objects.create(user)

            response_data = {
                "token": token,
                "user": build_user_data(user),
            }

        return Response(response_data, status=status.HTTP_201_CREATED)


class LoginView(APIView):
    """Авторизация пользователя Android-приложения по email и паролю."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]

        _, token = AuthToken.objects.create(user)

        return Response(
            {
                "token": token,
                "user": build_user_data(user),
            },
            status=status.HTTP_200_OK,
        )


class CurrentUserView(APIView):
    """Возвращает профиль текущего пользователя по Knox-токену."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(
            {"user": build_user_data(request.user)},
            status=status.HTTP_200_OK,
        )
