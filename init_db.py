"""Create the driver_locations table in Postgres."""

import psycopg2

from config import PG_CONN_STR

SQL = """
CREATE TABLE IF NOT EXISTS driver_locations (
    driver_id   TEXT PRIMARY KEY,
    message_id  TEXT NOT NULL,
    lat         DOUBLE PRECISION NOT NULL,
    long        DOUBLE PRECISION NOT NULL,
    time        TIME NOT NULL,
    vehicle_id  TEXT NOT NULL,
    number_plate TEXT NOT NULL,
    vehicle_name TEXT NOT NULL,
    updated_at  TIMESTAMP DEFAULT NOW()
);
"""

if __name__ == "__main__":
    conn = psycopg2.connect(PG_CONN_STR)
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute(SQL)
    conn.close()
    print("Table driver_locations created.")
