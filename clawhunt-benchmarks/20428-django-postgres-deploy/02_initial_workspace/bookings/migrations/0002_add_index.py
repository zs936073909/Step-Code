from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ('bookings', '0001_initial'),
    ]
    operations = [
        migrations.RunSQL(
            sql="CREATE INDEX bookings_staff_start_idx ON bookings_booking (staff_id, start_at)",
            reverse_sql="DROP INDEX IF EXISTS bookings_staff_start_idx",
        ),
    ]
