from django.db import transaction
from knox.models import AuthToken
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .api_serializers import RegistrationSerializer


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
                "user": {
                    "id": user.pk,
                    "email": user.email,
                    "first_name": user.first_name,
                    "last_name": user.last_name,
                    "phone": user.app_profile.phone,
                    "is_staff": user.is_staff,
                    "is_superuser": user.is_superuser,
                },
            }

        return Response(response_data, status=status.HTTP_201_CREATED)
