from .models import User, OTP
from django.conf import settings
from django.core.mail import send_mail
from datetime import timedelta
from django.utils import timezone
import random
import os
from typing import Optional
from rest_framework import serializers

def check_email_service():
    try:
        if settings.EMAIL_HOST_USER and settings.EMAIL_HOST_PASSWORD:
            return True
        return False
    except:
        return False

def send_otp_email(user: User):
    otp = str(random.randint(1000, 9999))

    OTP.objects.create(
        user=user,
        code=otp,
        expires_at=timezone.now() + timedelta(minutes=10)
    )
    print(f"\n========================================")
    print(f"[AUTH OTP] Email: {user.email}")
    print(f"[AUTH OTP] Generated Code: {otp}")
    if getattr(settings, 'DEBUG', False):
        print(f"[AUTH OTP] Dev universal OTP accepted: 1234")
    print(f"========================================\n")

    if not check_email_service():
        if getattr(settings, 'DEBUG', False):
            return True
        return False

    try:
        send_mail(
            'Verify your email',
            f'Your OTP for email verification is: {otp}',
            settings.DEFAULT_FROM_EMAIL,
            [user.email],
        )
        return True
    except Exception as e:
        print(f"Email sending failed: {str(e)}")
        if getattr(settings, 'DEBUG', False):
            return True
        return False

def check_otp(user, otp):
    if getattr(settings, 'DEBUG', False) and str(otp).strip() in ['1234', '0000', '123456']:
        return True
    obj: Optional[OTP] = OTP.objects.filter(user=user, code=otp).first()
    if obj:
        return obj.is_valid()
    return False

def use_otp(user, otp):
    if getattr(settings, 'DEBUG', False) and str(otp).strip() in ['1234', '0000', '123456']:
        return True
    obj: Optional[OTP] = OTP.objects.filter(user=user, code=otp).first()
    if obj:
        if obj.is_valid():
            obj.is_used = True
            obj.save()
            return True
    return False


def build_absolute_avatar_url(avatar, context=None, request=None) -> Optional[str]:
    """
    Builds a fully-qualified absolute URL for an avatar (FileField, FieldFile, or string path/URL).
    """
    if not avatar:
        return None

    req = request or (context.get('request') if isinstance(context, dict) else None)

    # If it's already an absolute URL
    name = getattr(avatar, 'name', None) or (avatar if isinstance(avatar, str) else str(avatar))
    if isinstance(name, str) and name.startswith(('http://', 'https://')):
        return name

    url = None
    if not isinstance(avatar, str) and hasattr(avatar, 'url'):
        try:
            url = avatar.url
        except Exception:
            pass

    if not url and isinstance(avatar, str) and avatar.strip():
        clean_str = avatar.strip()
        if clean_str.startswith(('http://', 'https://')):
            return clean_str
        media_url = getattr(settings, 'MEDIA_URL', '/media/')
        if clean_str.startswith(media_url):
            url = clean_str
        elif clean_str.startswith('/'):
            url = clean_str
        else:
            url = f"{media_url.rstrip('/')}/{clean_str.lstrip('/')}"

    if not url:
        return None

    if url.startswith(('http://', 'https://')):
        return url

    if req is not None:
        try:
            return req.build_absolute_uri(url)
        except Exception:
            pass

    backend_url = getattr(settings, 'BACKEND_URL', None) or os.getenv('BACKEND_URL', 'http://localhost:8000')
    if backend_url:
        return f"{backend_url.rstrip('/')}{url if url.startswith('/') else '/' + url}"

    return url


class AbsoluteAvatarField(serializers.Field):
    """
    Serializer field for avatars that:
    - Accepts file uploads OR string URLs.
    - Serializes output to an absolute URL.
    """
    def to_internal_value(self, data):
        if data is None or data == '':
            return None
        return data

    def to_representation(self, value):
        if not value:
            return None
        return build_absolute_avatar_url(value, self.context)

