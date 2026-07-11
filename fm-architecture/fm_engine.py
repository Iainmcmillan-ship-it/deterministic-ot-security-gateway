import asyncio, json, os, time, math, sqlite3, hmac, hashlib, signal, random

class MetamorphicDecoyEngine:
    def __init__(self):
        self.fake_directories = ["admin/config", "api/v2/auth", "secure/vault", "db/root"]
    def synthesize_decoy_response(self, client_seed: bytes) -> bytes:
        mutation_seed = int(hashlib.md5(client_seed).hexdigest(), 16)
        random.seed(mutation_seed)
        target_dir = random.choice(self.fake_directories)
        # STEP 5: POLYMORPHIC HONEY-TOKEN CANNIBAL INJECTION
        honey_token = f"CANARY_KEY_{hashlib.sha256(str(mutation_seed).encode()).hexdigest()[:24]}"
        decoy_json = {
            "status": "authenticated",
            "virtual_mount": f"/var/www/{target_dir}",
            "token_registry": honey_token,
            "canary_routing": True
        }
        body = json.dumps(decoy_json, indent=4)
        return f"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {len(body)}\r\nConnection: close\r\n\r\n{body}".encode()

class BehavioralAnalyzer:
    def __init__(self, window_size=20):
        self.window_size = window_size
        self.history = []
    def record_and_evaluate(self, value: float) -> bool:
        self.history.append(value)
        if len(self.history) > self.window_size: self.history.pop(0)
        if len(self.history) < 5: return False
        mean = sum(self.history) / len(self.history)
        variance = sum((x - mean) ** 2 for x in self.history) / len(self.history)
        std_dev = math.sqrt(variance)
        if std_dev == 0: return False
        return (abs(value - mean) / std_dev) > 3.0

class ProductionStateDB:
    def __init__(self, db_path="data/fm_firewall_state.db"):
        self.db_path = db_path
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS blacklist (ip TEXT PRIMARY KEY, timestamp REAL, reason TEXT)")
            conn.execute("CREATE TABLE IF NOT EXISTS peer_rep (node_id TEXT PRIMARY KEY, score REAL)")
            conn.commit()
    def is_blacklisted(self, ip: str) -> bool:
        with sqlite3.connect(self.db_path) as conn:
            return conn.execute("SELECT 1 FROM blacklist WHERE ip = ?", (ip,)).fetchone() is not None
    def add_to_blacklist(self, ip: str, reason: str):
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute("INSERT OR IGNORE INTO blacklist (ip, timestamp, reason) VALUES (?, ?, ?)", (ip, time.time(), reason))
                conn.commit()
        except: pass
    def clear_blacklist(self):
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute("DELETE FROM blacklist"); conn.commit()
        except: pass
    def adjust_peer_rep(self, node_id: str, delta: float):
        try:
            with sqlite3.connect(self.db_path) as conn:
                cur = conn.execute("SELECT score FROM peer_rep WHERE node_id = ?", (node_id,)).fetchone()
                score = max(0.0, min(2.0, (cur[0] if cur else 1.0) + delta))
                conn.execute("INSERT OR REPLACE INTO peer_rep (node_id, score) VALUES (?, ?)", (node_id, score))
                conn.commit()
        except: pass
    def get_peer_score(self, node_id: str) -> float:
        try:
            with sqlite3.connect(self.db_path) as conn:
                res = conn.execute("SELECT score FROM peer_rep WHERE node_id = ?", (node_id,)).fetchone()
                return res[0] if res else 1.0
        except: return 1.0
    def get_stats(self):
        try:
            with sqlite3.connect(self.db_path) as conn: return conn.execute("SELECT COUNT(*) FROM blacklist").fetchone()[0]
        except: return 0

class CognitiveProxyFirewall:
    def __init__(self):
        self.host, self.rules_file = "0.0.0.0", "data/rules.json"
        self.db = ProductionStateDB()
        self.behavior = BehavioralAnalyzer()
        self.decoy = MetamorphicDecoyEngine()
        self.rate_limiters = {}
        self.metrics = {"clean_forwards": 0, "honeypot_hijacks": 0, "rate_throttles": 0}
        self.discovered_peers = set()
        self.node_id = hashlib.sha256(str(time.time()).encode()).hexdigest()[:8]
        # STEP 3: ASYNC LOG THREAD-SAFE QUEUE INJECTION
        self.alert_queue = asyncio.Queue()
        self.running = True

    def load_rules(self):
        if os.path.exists(self.rules_file):
            with open(self.rules_file, 'r', encoding='utf-8-sig') as f: self.rules = json.load(f)
        else:
            self.rules = {"TCP": {"8888": {"action": "ALLOW", "scan_payload": True, "max_payload_bytes": 1000, "max_entropy": 6.0, "signatures": ["malicious_string", "drop_database"]}}}
            self.save_rules()

    def save_rules(self):
        with open(self.rules_file, 'w', encoding='utf-8') as f: json.dump(self.rules, f, indent=4)

    # STEP 2: DYNAMIC DISTRIBUTED RE-KEYING ROTATION MATRIX
    def get_current_mesh_key(self) -> bytes:
        time_epoch = int(time.time() / 300) # Rotates symmetric hash windows dynamically every 5 minutes
        return hashlib.sha256(f"shared_base_secret_vector_{time_epoch}".encode()).digest()

    async def start(self):
        self.load_rules()
        self.p_server = await asyncio.start_server(self.proxy_handler, self.host, 8888)
        self.d_server = await asyncio.start_server(self.dashboard_handler, self.host, 8000)
        
        loop = asyncio.get_running_loop()
        endpoint = await loop.create_datagram_endpoint(lambda: MeshProtocol(self), local_addr=("0.0.0.0", 5000))
        self.transport = endpoint[0]

        # Spawn Background Operational Workers
        asyncio.create_task(self.log_drain_worker())
        asyncio.create_task(self.peer_discovery_broadcast())

        for sig in (signal.SIGTERM, signal.SIGINT):
            try: loop.add_signal_handler(sig, lambda: asyncio.create_task(self.shutdown()))
            except NotImplementedError: pass

        print(f"[IMMUNE NETWORK ENGINE ACTIVE] Node ID: {self.node_id}")
        async with self.p_server, self.d_server: 
            await asyncio.gather(self.p_server.serve_forever(), self.d_server.serve_forever())

    # STEP 1: AUTOMATED PEER DISCOVERY PROTOCOL LOOP
    async def peer_discovery_broadcast(self):
        while self.running:
            discovery_packet = json.dumps({"type": "DISCOVER", "origin": self.node_id, "port": 5000}).encode()
            try:
                self.transport.sendto(discovery_packet, ("255.255.255.255", 5000))
            except: pass
            await asyncio.sleep(10)

    # STEP 3: ASYNC CO-ROUTINE LOG QUEUE DRAIN WORKER
    async def log_drain_worker(self):
        while self.running:
            try:
                log_line = await asyncio.wait_for(self.alert_queue.get(), timeout=1.0)
                with open("data/fm_security_alarms.log", "a", encoding="utf-8") as f:
                    f.write(log_line)
                self.alert_queue.task_done()
            except asyncio.TimeoutError: continue

    async def shutdown(self):
        if not self.running: return
        self.running = False
        self.p_server.close(); self.d_server.close(); self.transport.close()
        await self.p_server.wait_closed(); await self.d_server.wait_closed()
        asyncio.get_event_loop().stop()

    def broadcast_threat(self, ip_target: str, context: str):
        msg = f"{ip_target}:{context}:{time.time()}"
        signature = hmac.new(self.get_current_mesh_key(), msg.encode(), hashlib.sha256).hexdigest()
        packet = json.dumps({"origin": self.node_id, "payload": msg, "signature": signature}).encode()
        for peer in self.discovered_peers:
            try: self.transport.sendto(packet, peer)
            except: pass

    async def proxy_handler(self, client_reader, client_writer):
        client_endpoint = client_writer.get_extra_info('peername')
        if not client_endpoint: return
        client_ip = client_endpoint[0]
        try:
            payload = await client_reader.read(4096)
            if not payload: return
            sz = len(payload)
            rule = self.rules.get("TCP", {}).get("8888", {})
            
            trigger_decoy = False
            reason = "Clean"
            
            for sig in rule.get("signatures", []):
                if sig.strip() and sig.encode() in payload:
                    trigger_decoy = True
                    reason = f"Signature: '{sig}'"

            if self.behavior.record_and_evaluate(float(sz)) or self.db.is_blacklisted(client_ip):
                trigger_decoy = True
                reason = "Behavioral/Mesh Realignment"

            if trigger_decoy:
                self.metrics["honeypot_hijacks"] += 1
                self.db.add_to_blacklist(client_ip, reason)
                self.broadcast_threat(client_ip, "MITIGATION_ENGAGED")
                
                # Push alert onto non-blocking worker queue cleanly
                timestamp = time.strftime('%Y-%m-%d %H:%M:%S')
                self.alert_queue.put_nowait(f"[{timestamp}] [CRITICAL] Node={self.node_id} Blocked {client_ip} via {reason}\n")
                
                client_writer.write(self.decoy.synthesize_decoy_response(payload))
                await client_writer.drain(); return

            self.metrics["clean_forwards"] += 1
            client_writer.write(b"HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\n\r\nSUCCESS\n")
            await client_writer.drain()
        except: pass
        finally: client_writer.close()

    async def dashboard_handler(self, reader, writer):
        try:
            data = await reader.read(2048)
            req = data.decode('utf-8', errors='ignore')
            if not req: return
            if "POST /update-rules" in req:
                if "clear_bans" in req: self.db.clear_blacklist()
                writer.write(b"HTTP/1.1 303 See Other\r\nLocation: /\r\n\r\n")
                await writer.drain(); return
            total_bans = self.db.get_stats()
            total = sum(self.metrics.values()) + total_bans
            def p(v): return round((v / total) * 100, 1) if total > 0 else 0
            rule = self.rules["TCP"]["8888"]
            with open("index.html", "r", encoding="utf-8") as f: html_tmpl = f.read()
            ui_content = html_tmpl.format(
                node_identity=self.node_id, peer_count=len(self.discovered_peers),
                clean_forwards=self.metrics['clean_forwards'], p_clean=p(self.metrics['clean_forwards']),
                honeypot_hijacks=self.metrics['honeypot_hijacks'], p_honeypot=p(self.metrics['honeypot_hijacks']),
                rate_throttles=self.metrics['rate_throttles'], p_throttle=p(self.metrics['rate_throttles']),
                total_bans=total_bans, p_bans=p(total_bans), max_payload_bytes=rule['max_payload_bytes'],
                max_entropy=rule['max_entropy'], sig_box="\n".join(rule["signatures"])
            )
            response = f"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nConnection: close\r\n\r\n{ui_content}"
            writer.write(response.encode('utf-8')); await writer.drain()
        except: pass
        finally: writer.close()

class MeshProtocol(asyncio.DatagramProtocol):
    def __init__(self, firewall): self.fw = firewall
    def datagram_received(self, data, addr):
        try:
            packet = json.loads(data.decode())
            
            # Auto Discovery Registration Execution
            if packet.get("type") == "DISCOVER" and packet["origin"] != self.fw.node_id:
                self.fw.discovered_peers.add((addr[0], int(packet["port"])))
                return

            origin, payload, signature = packet["origin"], packet["payload"], packet["signature"]
            expected = hmac.new(self.fw.get_current_mesh_key(), payload.encode(), hashlib.sha256).hexdigest()
            if not hmac.compare_digest(expected, signature): return
            
            # STEP 4: SYBIL ATTACK DISADVANTAGE WEIGHTING
            if self.fw.db.get_peer_score(origin) < 0.4: return
            
            target_ip, context, timestamp = payload.split(":")
            self.fw.db.add_to_blacklist(target_ip, f"MESH via {origin}")
            self.fw.db.adjust_peer_rep(origin, 0.05)
        except: pass

if __name__ == '__main__':
    asyncio.run(CognitiveProxyFirewall().start())
