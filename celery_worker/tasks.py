import logging

import psycopg2
import psycopg2.extras
import redis as sync_redis

from config import PG_CONN_STR, REDIS_DATA_URL
from .app import app

logger = logging.getLogger(__name__)

UPSERT_SQL = """
    INSERT INTO driver_locations
        (driver_id, message_id, lat, long, time, vehicle_id, number_plate, vehicle_name, updated_at)
    VALUES
        (%(driver_id)s, %(message_id)s, %(lat)s, %(long)s, %(time)s,
         %(vehicle_id)s, %(number_plate)s, %(vehicle_name)s, NOW())
    ON CONFLICT (driver_id) DO UPDATE SET
        message_id   = EXCLUDED.message_id,
        lat          = EXCLUDED.lat,
        long         = EXCLUDED.long,
        time         = EXCLUDED.time,
        vehicle_id   = EXCLUDED.vehicle_id,
        number_plate = EXCLUDED.number_plate,
        vehicle_name = EXCLUDED.vehicle_name,
        updated_at   = NOW();
"""


@app.task
def flush_redis_to_postgres():
    r = sync_redis.Redis.from_url(REDIS_DATA_URL, decode_responses=True)

    keys = r.keys("driver:*")
    if not keys:
        return

    pipe = r.pipeline()
    for key in keys:
        pipe.hgetall(key)
    results = pipe.execute()

    rows = []
    for key, data in zip(keys, results):
        if not data:
            continue
        driver_id = key.removeprefix("driver:")
        rows.append({
            "driver_id": driver_id,
            "message_id": data["message_id"],
            "lat": float(data["lat"]),
            "long": float(data["long"]),
            "time": data["time"],
            "vehicle_id": data["vehicle_id"],
            "number_plate": data["number_plate"],
            "vehicle_name": data["vehicle_name"],
        })

    if not rows:
        return

    conn = psycopg2.connect(PG_CONN_STR)
    try:
        with conn.cursor() as cur:
            psycopg2.extras.execute_batch(cur, UPSERT_SQL, rows)
        conn.commit()
        logger.info("Flushed %d driver locations to Postgres", len(rows))
    except Exception:
        conn.rollback()
        logger.exception("Failed to flush to Postgres")
    finally:
        conn.close()

    r.close()
