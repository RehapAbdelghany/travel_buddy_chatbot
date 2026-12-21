import os
from dotenv import load_dotenv
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.store.postgres import PostgresStore

load_dotenv()

DB_URI = os.getenv("DATABASE_URI")
if not DB_URI:
    raise RuntimeError("DATABASE_URI is not set. Add it to your .env file.")

# Pool واحد بيتشارك بين الـ store والـ checkpointer
pool = ConnectionPool(
    conninfo=DB_URI,
    max_size=10,
    kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row},
    open=True,
)

# Long-term memory (الـ preferences)
store = PostgresStore(conn=pool)

# Short-term memory (تاريخ المحادثة لكل thread)
checkpointer = PostgresSaver(pool)

# بيعمل الجداول أول مرة (وأي مرة بعدها بيتأكد إنها موجودة بس)
store.setup()
checkpointer.setup()