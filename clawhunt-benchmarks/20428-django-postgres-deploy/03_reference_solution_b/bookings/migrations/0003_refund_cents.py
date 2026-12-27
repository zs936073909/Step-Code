from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('bookings', '0002_add_index'),
    ]
    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunSQL(
                    sql="ALTER TABLE bookings_booking ADD COLUMN IF NOT EXISTS refund_cents integer NOT NULL DEFAULT 0",
                    reverse_sql="ALTER TABLE bookings_booking DROP COLUMN IF EXISTS refund_cents",
                ),
            ],
            state_operations=[
                migrations.AddField(
                    model_name='booking',
                    name='refund_cents',
                    field=models.PositiveIntegerField(default=0),
                ),
            ],
        ),
    ]
