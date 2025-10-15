import sqlite3
import threading

class SQLiteConnectionManager:
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls, db_path="logs.db"):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:  # double-checked locking
                    cls._instance = super().__new__(cls)
                    cls._instance._init_connection(db_path)
        return cls._instance
    
    def _init_connection(self, db_path):
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.cursor = self.conn.cursor()
        self._create_table()
    
    def _create_table(self):
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT,
                level TEXT,
                logger TEXT,
                message TEXT
            )
        """)
        self.conn.commit()
    
    def get_connection(self):
        return self.conn, self.cursor