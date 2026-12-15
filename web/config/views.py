import os

from django.shortcuts import render


def landing_page(request):
    """Public SandStream landing page."""
    context = {
        "android_url": os.getenv("SANDSTREAM_ANDROID_APK_URL") or os.getenv("SANDSTREAM_ANDROID_URL", ""),
        "telegram_url": os.getenv("SANDSTREAM_TELEGRAM_URL", "https://t.me/sand_stream_bot"),
        "contact_email": os.getenv("SANDSTREAM_CONTACT_EMAIL", ""),
        "privacy_url": os.getenv("SANDSTREAM_PRIVACY_URL", ""),
    }
    return render(request, "landing/index.html", context)