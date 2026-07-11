import sqlite3, os, time
class ProductionStateDB:
    def __init__(self, db_path="data/fm_firewall_state.db"):
        self.db_path = db_path
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self.conn = sqlite3.connect(self.db_path)
        self.conn.execute("PRAGMA journal_mode=WAL;")
        self.conn.execute("PRAGMA synchronous=NORMAL;")
        self.conn.execute("PRAGMA mmap_size=268435456;")
        with self.conn:
            self.conn.execute("CREATE TABLE IF NOT EXISTS blacklist (ip TEXT PRIMARY KEY, timestamp REAL, reason TEXT)")
            self.conn.execute("CREATE TABLE IF NOT EXISTS peer_rep (node_id TEXT PRIMARY KEY, score REAL)")
            self.conn.execute("CREATE TABLE IF NOT EXISTS consensus_ledger (ip TEXT, reporting_node TEXT, score REAL, timestamp REAL, PRIMARY KEY(ip, reporting_node))")
            self.conn.execute("CREATE TABLE IF NOT EXISTS behavioral_history (id INTEGER PRIMARY KEY AUTOINCREMENT, datapoint REAL, timestamp REAL)")
    def is_blacklisted(self, ip: str) -> bool:
        res = self.conn.execute("SELECT 1 FROM blacklist WHERE ip = ?", (ip,)).fetchone()
        return res is not None
    def add_to_blacklist(self, ip: str, reason: str):
        try:
            with self.conn: self.conn.execute("INSERT OR IGNORE INTO blacklist (ip, timestamp, reason) VALUES (?, ?, ?)", (ip, time.time(), reason))
        except: pass
    def register_consensus_vote(self, target_ip: str, reporting_node: str, weight: float, context: str) -> bool:
        try:
            with self.conn: self.conn.execute("INSERT OR REPLACE INTO consensus_ledger (ip, reporting_node, score, timestamp) VALUES (?, ?, ?, ?)", (target_ip, reporting_node, weight, time.time()))
            boundary = time.time() - 600
            res = self.conn.execute("SELECT SUM(score) FROM consensus_ledger WHERE ip = ? AND timestamp > ?", (target_ip, boundary)).fetchone()
            total_weight = res[0] if res and res[0] else 0.0
            if total_weight >= 1.0:
                self.add_to_blacklist(target_ip, f"CONSENSUS_QUORUM: {context}")
                return True
        except: pass
        return False
    def prune_expired_data(self, ttl_seconds=86400):
        try:
            boundary = time.time() - ttl_seconds
            with self.conn:
                self.conn.execute("DELETE FROM blacklist WHERE timestamp < ?", (boundary,))
                self.conn.execute("DELETE FROM consensus_ledger WHERE timestamp < ?", (boundary,))
        except: pass
    def adjust_peer_rep(self, node_id: str, delta: float):
        try:
            cur = self.conn.execute("SELECT score FROM peer_rep WHERE node_id = ?", (node_id,)).fetchone()
            score = max(0.0, min(2.0, (cur[0] if cur else 1.0) + delta))
            with self.conn: self.conn.execute("INSERT OR REPLACE INTO peer_rep (node_id, score) VALUES (?, ?)", (node_id, score))
        except: pass
    def get_peer_score(self, node_id: str) -> float:
        res = self.conn.execute("SELECT score FROM peer_rep WHERE node_id = ?", (node_id,)).fetchone()
        return res[0] if res else 1.0
    def get_stats(self):
        try: return self.conn.execute("SELECT COUNT(*) FROM blacklist").fetchone()[0]
        except: return 0
