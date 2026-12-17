import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        (
            "movements",
            "0002_alter_movement_options_remove_movement_cancelled_and_more",
        ),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AlterModelOptions(
            name="movement",
            options={
                "ordering": ("-scheduled_for", "-created_at", "-pk"),
                "permissions": [
                    ("manage_all_movements", "Управлять всеми перемещениями")
                ],
                "verbose_name": "Перемещение",
                "verbose_name_plural": "Перемещения",
            },
        ),
        migrations.AddField(
            model_name="movement",
            name="owner",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="movements",
                to=settings.AUTH_USER_MODEL,
                verbose_name="Автор",
            ),
        ),
    ]
