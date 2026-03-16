import os

from dotenv import load_dotenv

load_dotenv()

REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
REDIS_BROKER_DB = int(os.getenv("REDIS_BROKER_DB", "1"))
REDIS_DATA_DB = int(os.getenv("REDIS_DATA_DB", "0"))

REDIS_BROKER_URL = f"redis://{REDIS_HOST}:{REDIS_PORT}/{REDIS_BROKER_DB}"
REDIS_DATA_URL = f"redis://{REDIS_HOST}:{REDIS_PORT}/{REDIS_DATA_DB}"

POSTGRES_HOST = os.getenv("POSTGRES_HOST", "localhost")
POSTGRES_PORT = int(os.getenv("POSTGRES_PORT", "5432"))
POSTGRES_DB = os.getenv("POSTGRES_DB", "pulse")
POSTGRES_USER = os.getenv("POSTGRES_USER", "pulse")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "pulse")

PG_CONN_STR = (
    f"host={POSTGRES_HOST} port={POSTGRES_PORT} "
    f"dbname={POSTGRES_DB} user={POSTGRES_USER} password={POSTGRES_PASSWORD}"
)
