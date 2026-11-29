from django.db import migrations

def seed_app_verification_data(apps, schema_editor):
    AppVerification = apps.get_model('main', 'AppVerification')
    
    # Initial Android record
    if not AppVerification.objects.filter(platform='ANDROID').exists():
        AppVerification.objects.create(
            platform='ANDROID',
            name='Default Android App',
            package_name='com.example.newproject',
            fingerprints='C0:7B:6F:93:BD:E7:B9:8F:1F:56:FF:A5:DD:87:82:4A:D2:C5:ED:EC:0B:47:D0:56:51:34:48:1B:04:01:DE:2E',
            relation='delegate_permission/common.handle_all_urls',
            is_active=True
        )

    # Initial iOS record
    if not AppVerification.objects.filter(platform='IOS').exists():
        AppVerification.objects.create(
            platform='IOS',
            name='Default iOS App',
            package_name='com.example.newproject',
            team_id='TEAMID',
            paths='*',
            is_active=True
        )

def unseed_app_verification_data(apps, schema_editor):
    AppVerification = apps.get_model('main', 'AppVerification')
    AppVerification.objects.filter(package_name='com.example.newproject').delete()


class Migration(migrations.Migration):

    dependencies = [
        ('main', '0009_appverification'),
    ]

    operations = [
        migrations.RunPython(seed_app_verification_data, unseed_app_verification_data),
    ]
