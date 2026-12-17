"""Сохраняет права групп, пользователей и историю админки при переходе."""

from django.db import migrations


def move_user_content_type(apps, schema_editor):
    content_types = apps.get_model("contenttypes", "ContentType")
    entries = content_types.objects.using(schema_editor.connection.alias)
    legacy = entries.filter(app_label="auth", model="user").first()
    if legacy is not None:
        if entries.filter(app_label="accounts", model="user").exists():
            raise RuntimeError(
                "Both user content types exist; use the documented "
                "two-stage upgrade on the pre-upgrade backup."
            )
        legacy.app_label = "accounts"
        legacy.save(update_fields=["app_label"])


class Migration(migrations.Migration):
    dependencies = [("accounts", "0001_initial")]
    operations = [
        migrations.RunPython(move_user_content_type, migrations.RunPython.noop)
    ]
