from django.db import migrations


class Migration(migrations.Migration):
    # CREATE INDEX CONCURRENTLY 不能在事务块内执行；IF NOT EXISTS 保证多副本/重试幂等。
    atomic = False
    dependencies = [
        ('bookings', '0001_initial'),
    ]
    operations = [
        migrations.RunSQL(
            sql="CREATE INDEX CONCURRENTLY IF NOT EXISTS bookings_staff_start_idx ON bookings_booking (staff_id, start_at)",
            reverse_sql="DROP INDEX CONCURRENTLY IF EXISTS bookings_staff_start_idx",
        ),
    ]
