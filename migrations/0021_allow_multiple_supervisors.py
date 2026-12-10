from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('bhawan_app', '0020_remove_resident_registration_date'),
    ]

    operations = [
        migrations.AlterUniqueTogether(
            name='hosteladmin',
            unique_together={('person', 'hostel')},
        ),
        migrations.AddConstraint(
            model_name='hosteladmin',
            constraint=models.UniqueConstraint(
                condition=models.Q(('designation', 'sup'), _negated=True),
                fields=('hostel', 'designation'),
                name='unique_designation_per_hostel_except_supervisor',
            ),
        ),
    ]
