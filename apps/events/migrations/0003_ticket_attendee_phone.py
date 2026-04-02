from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('events', '0002_event_description'),
    ]

    operations = [
        migrations.AddField(
            model_name='ticket',
            name='attendee_phone',
            field=models.CharField(blank=True, max_length=20),
        ),
    ]
