import logging
import threading
import time
import sqlite3
from queue import Queue, Empty

class SQLiteLoggingHandler(logging.Handler):
    """
    SQLite logging handler with batch inserts and unified support
    for logs and metrics (via insert_record method).
    """
    def __init__(self, db_path="system_logs.db", batch_size=50, flush_interval=1.0, source="unknown"):
        super().__init__()
        self.db_path = db_path
        self.batch_size = batch_size
        self.flush_interval = flush_interval
        self.source = source
        self.queue = Queue()
        self._stop_event = threading.Event()

        self._init_database()

        self.worker_thread = threading.Thread(target=self._worker, daemon=True)
        self.worker_thread.start()

    # database initialization
    def _init_database(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT,
                func TEXT,
                level TEXT,
                lineno INTEGER,
                logger TEXT,
                message TEXT,
                module TEXT,
                process INTEGER,
                thread INTEGER,
                time INTEGER
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS metrics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT,
                class TEXT,
                func TEXT,
                num_records REAL,
                latency_ms REAL,
                throughput REAL,
                memory_MB REAL,
                p50 REAL,
                p95 REAL,
                p99 REAL,
                time INTEGER
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS latency_metrics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT,
                class TEXT,
                func TEXT,
                latency_ms REAL,
                time INTEGER
            )
        """)


        conn.commit()
        conn.close()

    # === Add a record to the queue ===
    def emit(self, record):
        """Add a log record (standard logging record) to the queue."""
        try:
            ts = int(record.created * 1000)
            data = {
                "table": "logs",
                "values": (
                    self.source,
                    record.funcName,
                    record.levelname,
                    record.lineno,
                    record.name,
                    record.getMessage(),
                    record.module,
                    record.process,
                    record.thread,
                    ts,
                ),
            }
            self.queue.put(data)
        except Exception:
            self.handleError(record)

    # === Generic API for external use (e.g. metrics) ===
    def insert_record(self, table: str, data: dict):
        """
        Insert any record into a given table.
        'data' is a dict of column: value
        """
        if not data:
            return
        placeholders = ", ".join(["?"] * len(data))
        columns = ", ".join(data.keys())
        values = tuple(data.values())

        self.queue.put({
            "table": table,
            "query": f"INSERT INTO {table} ({columns}) VALUES ({placeholders})",
            "values": values,
        })

    # === Background worker process ===
    def _worker(self):
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        cursor = conn.cursor()
        buffers = {"logs": [], "metrics": []}
        last_flush = time.time()

        try:
            while not self._stop_event.is_set() or not self.queue.empty():
                try:
                    item = self.queue.get(timeout=0.1)
                    table = item.get("table")

                    if "query" in item:  # generic insert (metrics etc.)
                        buffers.setdefault(table, []).append((item["query"], item["values"]))
                    else:  # standard log record
                        buffers["logs"].append(item["values"])

                    self.queue.task_done()

                except Empty:
                    pass

                now = time.time()
                if now - last_flush >= self.flush_interval:
                    self._flush_buffers(cursor, conn, buffers)
                    last_flush = now

            # Flush before exit
            self._flush_buffers(cursor, conn, buffers)

        finally:
            conn.close()

    def _flush_buffers(self, cursor, conn, buffers):
        """Flush all buffers (logs + metrics)."""
        for table, items in buffers.items():
            if not items:
                continue

            try:
                if table == "logs":
                    cursor.executemany("""
                        INSERT INTO logs (source, func, level, lineno, logger, message, module, process, thread, time)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, items)
                else:
                    for q, v in items:
                        cursor.execute(q, v)
                conn.commit()
            except sqlite3.Error as e:
                print(f"SQLite error during flush ({table}): {e}")
            buffers[table].clear()

    def close(self):
        self._stop_event.set()
        if self.worker_thread.is_alive():
            self.worker_thread.join(timeout=5)
        super().close()
