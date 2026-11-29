from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('coaches', '0017_bookingreschedulerequest'),
    ]

    operations = [
        migrations.AlterField(
            model_name='coachfollowup',
            name='frequency',
            field=models.CharField(max_length=50),
        ),
    ]
