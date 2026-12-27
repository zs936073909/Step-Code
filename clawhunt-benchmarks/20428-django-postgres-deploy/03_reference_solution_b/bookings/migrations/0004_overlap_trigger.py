from django.db import migrations

TRIGGER_FN_SQL = '''
CREATE OR REPLACE FUNCTION bookings_guard_overlap_fn() RETURNS trigger AS $$
BEGIN
  IF NEW.status IN ('confirmed', 'completed') THEN
    PERFORM pg_advisory_xact_lock(7741001, NEW.staff_id::int);
    IF EXISTS (
      SELECT 1 FROM bookings_booking b
      WHERE b.staff_id = NEW.staff_id
        AND b.status IN ('confirmed', 'completed')
        AND b.start_at < NEW.end_at
        AND NEW.start_at < b.end_at
        AND b.id <> NEW.id
    ) THEN
      RAISE EXCEPTION 'slot_overlap_violation' USING ERRCODE = '23P01';
    END IF;
  END IF;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;
'''

DROP_FN_SQL = "DROP TRIGGER IF EXISTS trg_booking_overlap_guard ON bookings_booking; DROP FUNCTION IF EXISTS bookings_guard_overlap_fn();"

CREATE_TRIGGERS_SQL = (
    "CREATE TRIGGER trg_booking_overlap_guard BEFORE INSERT OR UPDATE ON bookings_booking "
    "FOR EACH ROW EXECUTE FUNCTION bookings_guard_overlap_fn();"
)


class Migration(migrations.Migration):
    dependencies = [
        ('bookings', '0003_refund_cents'),
    ]
    operations = [
        migrations.RunSQL(sql=DROP_FN_SQL, reverse_sql=migrations.RunSQL.noop),
        migrations.RunSQL(sql=TRIGGER_FN_SQL, reverse_sql=migrations.RunSQL.noop),
        migrations.RunSQL(sql=CREATE_TRIGGERS_SQL, reverse_sql=DROP_FN_SQL),
    ]
