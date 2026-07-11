import math, time
class PersistentBehavioralAnalyzer:
    def __init__(self, db_conn, window_size=20):
        self.db = db_conn
        self.window_size = window_size
        self.history = []
        self.load_baseline_from_db()
    def load_baseline_from_db(self):
        try:
            res = self.db.execute("SELECT datapoint FROM behavioral_history ORDER BY id DESC LIMIT ?", (self.window_size,)).fetchall()
            self.history = [row[0] for row in reversed(res)]
        except: pass
    def record_and_evaluate(self, value: float) -> bool:
        self.history.append(value)
        try:
            self.db.execute("INSERT INTO behavioral_history (datapoint, timestamp) VALUES (?, ?)", (value, time.time()))
            self.db.commit()
        except: pass
        if len(self.history) > self.window_size: self.history.pop(0)
        if len(self.history) < 5: return False
        mean = sum(self.history) / len(self.history)
        variance = sum((x - mean) ** 2 for x in self.history) / len(self.history)
        std_dev = math.sqrt(variance)
        if std_dev == 0: return False
        return (abs(value - mean) / std_dev) > 3.0
