from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("academico", "0001_initial"),
    ]

    operations = [
        migrations.AlterField(
            model_name="materia",
            name="nombre_materia",
            field=models.CharField(max_length=255),
        ),
    ]
