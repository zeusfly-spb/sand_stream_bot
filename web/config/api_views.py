import json
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.shortcuts import get_object_or_404
from catalog.models import MaterialType, City, Listing, ListingPhoto, Subscription
from accounts.models import TelegramUser

def user_to_dict(user):
    if not user:
        return None
    return {
        "id": user.id,
        "telegram_id": user.telegram_id,
        "username": user.username or "",
        "first_name": user.first_name or "",
        "last_name": user.last_name or "",
        "phone": user.phone or "",
        "role": user.role or "user",
        "is_blocked": user.is_blocked,
        "created_at": user.created_at.isoformat() if user.created_at else None
    }

def material_to_dict(m):
    if not m:
        return None
    return {
        "id": m.id,
        "name": m.name,
        "slug": m.slug,
        "is_active": m.is_active
    }

def city_to_dict(c):
    if not c:
        return None
    return {
        "id": c.id,
        "name": c.name,
        "region": c.region,
        "latitude": float(c.latitude) if c.latitude else None,
        "longitude": float(c.longitude) if c.longitude else None,
        "is_active": c.is_active
    }

def listing_to_dict(l):
    photos = [{
        "id": p.id,
        "image": p.image.url if p.image else "",
        "position": p.position
    } for p in l.photos.all()]
    return {
        "id": str(l.id),
        "seller": user_to_dict(l.seller),
        "material_type": material_to_dict(l.material_type),
        "city": city_to_dict(l.city),
        "material_raw": l.material_raw,
        "city_raw": l.city_raw,
        "title": l.title,
        "description": l.description,
        "price": float(l.price) if l.price else None,
        "price_unit": l.price_unit,
        "quantity": float(l.quantity) if l.quantity and str(l.quantity).replace('.', '', 1).isdigit() else None,
        "quantity_unit": l.quantity_unit,
        "contact_name": l.contact_name,
        "contact_phone": l.contact_phone,
        "address": l.address,
        "status": l.status,
        "photos": photos,
        "created_at": l.created_at.isoformat() if l.created_at else None,
        "published_at": l.published_at.isoformat() if l.published_at else None
    }

def subscription_to_dict(s):
    return {
        "id": s.id,
        "subscriber": s.subscriber.telegram_id if s.subscriber else 0,
        "material_type": material_to_dict(s.material_type),
        "city": city_to_dict(s.city),
        "is_active": s.is_active
    }

@csrf_exempt
def materials_list(request):
    items = MaterialType.objects.filter(is_active=True)
    return JsonResponse([material_to_dict(m) for m in items], safe=False)

@csrf_exempt
def cities_list(request):
    items = City.objects.filter(is_active=True)
    return JsonResponse([city_to_dict(c) for c in items], safe=False)

@csrf_exempt
def listings_view(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            telegram_id = data.get("seller_telegram_id") or data.get("telegram_id")
            seller = TelegramUser.objects.filter(telegram_id=telegram_id).first()
            if not seller:
                seller = TelegramUser.objects.create(telegram_id=telegram_id or 123456789, first_name="User")

            material_type_id = data.get("material_type_id")
            material_type = MaterialType.objects.filter(id=material_type_id).first() if material_type_id else None

            city_id = data.get("city_id")
            city = City.objects.filter(id=city_id).first() if city_id else None

            listing = Listing.objects.create(
                seller=seller,
                material_type=material_type,
                city=city,
                title=data.get("title", "Без названия"),
                description=data.get("description", ""),
                price=data.get("price"),
                price_unit=data.get("price_unit", ""),
                quantity=str(data.get("quantity", "")),
                quantity_unit=data.get("quantity_unit", ""),
                contact_name=data.get("contact_name", ""),
                contact_phone=data.get("contact_phone", ""),
                address=data.get("address", ""),
                status="active"
            )
            return JsonResponse(listing_to_dict(listing), status=201)
        except Exception as e:
            return JsonResponse({"error": str(e)}, status=400)

    # GET listings
    qs = Listing.objects.filter(status="active")
    mat_type = request.GET.get("material_type")
    if mat_type:
        qs = qs.filter(material_type_id=mat_type)
    city = request.GET.get("city")
    if city:
        qs = qs.filter(city_id=city)
    search = request.GET.get("search")
    if search:
        qs = qs.filter(title__icontains=search) | qs.filter(description__icontains=search)

    return JsonResponse([listing_to_dict(l) for l in qs], safe=False)

@csrf_exempt
def listing_detail_view(request, pk):
    listing = get_object_or_404(Listing, pk=pk)
    return JsonResponse(listing_to_dict(listing))

@csrf_exempt
def users_view(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            telegram_id = data.get("telegram_id")
            user, created = TelegramUser.objects.get_or_create(
                telegram_id=telegram_id,
                defaults={
                    "first_name": data.get("first_name", f"User {telegram_id}"),
                    "username": data.get("username", ""),
                    "role": data.get("role", "user")
                }
            )
            return JsonResponse(user_to_dict(user))
        except Exception as e:
            return JsonResponse({"error": str(e)}, status=400)

    telegram_id = request.GET.get("telegram_id")
    qs = TelegramUser.objects.all()
    if telegram_id:
        qs = qs.filter(telegram_id=telegram_id)
    return JsonResponse([user_to_dict(u) for u in qs], safe=False)

@csrf_exempt
def subscriptions_view(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            telegram_id = data.get("telegram_id")
            user = TelegramUser.objects.filter(telegram_id=telegram_id).first()
            if not user:
                return JsonResponse({"error": "User not found"}, status=404)

            sub, _ = Subscription.objects.get_or_create(
                subscriber=user,
                material_type_id=data.get("material_type_id"),
                city_id=data.get("city_id"),
                defaults={"is_active": True}
            )
            return JsonResponse(subscription_to_dict(sub), status=201)
        except Exception as e:
            return JsonResponse({"error": str(e)}, status=400)

    telegram_id = request.GET.get("telegram_id")
    qs = Subscription.objects.all()
    if telegram_id:
        qs = qs.filter(subscriber__telegram_id=telegram_id)
    return JsonResponse([subscription_to_dict(s) for s in qs], safe=False)
