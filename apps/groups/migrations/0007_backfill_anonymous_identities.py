import random
from django.db import migrations


def backfill_anonymous_identities(apps, schema_editor):
    GroupPost = apps.get_model('groups', 'GroupPost')
    AnonymousIdentity = apps.get_model('groups', 'AnonymousIdentity')

    anonymous_posts = GroupPost.objects.filter(is_anonymous=True).select_related('post', 'group')
    for gp in anonymous_posts:
        if not gp.group_id or not gp.post_id:
            continue
        post = gp.post
        if not post or not getattr(post, 'user_id', None):
            # Do not guess the owner of records whose user association is missing
            continue

        existing_identity = AnonymousIdentity.objects.filter(
            group_id=gp.group_id,
            user_id=post.user_id
        ).first()

        if not existing_identity:
            taken_numbers = set(
                AnonymousIdentity.objects.filter(group_id=gp.group_id).values_list('public_number', flat=True)
            )
            user_numbers = set(
                AnonymousIdentity.objects.filter(user_id=post.user_id).values_list('public_number', flat=True)
            )
            unavailable = taken_numbers | user_numbers

            candidate = None
            for _ in range(100):
                n = random.randint(100, 999999)
                if n not in unavailable:
                    candidate = n
                    break
            if candidate is None:
                candidate = max(unavailable, default=99) + 1

            AnonymousIdentity.objects.create(
                group_id=gp.group_id,
                user_id=post.user_id,
                public_number=candidate
            )


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('groups', '0006_anonymousidentity'),
    ]

    operations = [
        migrations.RunPython(backfill_anonymous_identities, reverse_code=noop),
    ]
