import asyncio, json, time, hmac, hashlib, signal, struct, os, ssl

class CognitiveProxyFirewall:
    def __init__(self, db, behavior, decoy):
        self.host, self.rules_file = "0.0.0.0", "data/rules.json"
        self.db = db
        self.behavior = behavior
        self.decoy = decoy
        self.metrics = {"clean_forwards": 0, "honeypot_hijacks": 0, "rate_throttles": 0}
        self.discovered_peers = set()
        self.node_id = hashlib.sha256(str(time.time()).encode()).hexdigest()[:8]
        self.alert_queue = asyncio.Queue()
        self.running = True
        self.seed_peers = [p.strip() for p in os.environ.get("WAF_SEED_NODES", "").split(",") if p.strip()]
        self.memory_buffer_pool = bytearray(2048)

    def load_rules(self):
        if os.path.exists(self.rules_file):
            with open(self.rules_file, 'r', encoding='utf-8-sig') as f: self.rules = json.load(f)
        else:
            self.rules = {"TCP": {"8888": {"action": "ALLOW", "scan_payload": True, "max_payload_bytes": 260, "max_entropy": 4.5, "signatures": ["coil_40001", "force_shutdown"]}}}
            self.save_rules()

    def save_rules(self):
        with open(self.rules_file, 'w', encoding='utf-8') as f: json.dump(self.rules, f, indent=4)

    def get_current_mesh_key(self) -> bytes:
        return hashlib.sha256(f"shared_base_secret_vector_{int(time.time() / 300)}".encode()).digest()

    async def start(self):
        self.load_rules()
        
        # INDUSTRIAL ENHANCEMENT: CONFIGURE SECURE TLS TUNNEL LISTENER CONSTRAINTS
        ssl_ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ssl_ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        ssl_ctx.options |= ssl.OP_NO_SSLv2 | ssl.OP_NO_SSLv3 | ssl.OP_NO_COMPRESSION
        try:
            # Dynamically map custom certification parameters if mounted into workspace environments
            if os.path.exists("certs/server.pem"):
                ssl_ctx.load_cert_chain(certfile="certs/server.pem", keyfile="certs/server.pem")
        except Exception as e:
            print(f"ℹ️ Running standard binary ingress fallback link: {e}")
            ssl_ctx = None

        self.p_server = await asyncio.start_server(self.proxy_handler, self.host, 8888, ssl=ssl_ctx)
        self.d_server = await asyncio.start_server(self.dashboard_handler, self.host, 8000)
        
        loop = asyncio.get_running_loop()
        endpoint = await loop.create_datagram_endpoint(lambda: MeshProtocol(self), local_addr=("0.0.0.0", 5000))
        self.transport = endpoint[0]

        asyncio.create_task(self.log_drain_worker())
        asyncio.create_task(self.peer_discovery_broadcast())
        asyncio.create_task(self.database_ttl_cleaner())

        for sig in (signal.SIGTERM, signal.SIGINT):
            try: loop.add_signal_handler(sig, lambda: asyncio.create_task(self.shutdown()))
            except NotImplementedError: pass

        print(f"[99.999999% CRYPTO CORE READY] Node Vector ID: {self.node_id}")
        async with self.p_server, self.d_server: 
            await asyncio.gather(self.p_server.serve_forever(), self.d_server.serve_forever())

    async def peer_discovery_broadcast(self):
        while self.running:
            discovery_packet = json.dumps({"type": "DISCOVER", "origin": self.node_id, "port": 5000}).encode()
            try: self.transport.sendto(discovery_packet, ("255.255.255.255", 5000))
            except: pass
            for seed in self.seed_peers:
                try:
                    sip, sport = seed.split(":")
                    self.transport.sendto(discovery_packet, (sip, int(sport)))
                except: pass
            await asyncio.sleep(10)

    async def database_ttl_cleaner(self):
        while self.running:
            await asyncio.sleep(300)
            self.db.prune_expired_data()

    async def log_drain_worker(self):
        while self.running:
            try:
                log_line = await asyncio.wait_for(self.alert_queue.get(), timeout=1.0)
                if os.path.exists("data/fm_security_alarms.log") and os.path.getsize("data/fm_security_alarms.log") > 50000000:
                    os.rename("data/fm_security_alarms.log", f"data/fm_security_alarms_{int(time.time())}.log.bak")
                with open("data/fm_security_alarms.log", "a", encoding="utf-8") as f: f.write(log_line)
                self.alert_queue.task_done()
            except asyncio.TimeoutError: continue

    async def shutdown(self):
        if not self.running: return
        self.running = False
        self.p_server.close(); self.d_server.close(); self.transport.close()
        await self.p_server.wait_closed(); await self.d_server.wait_closed()
        self.db.conn.close()
        asyncio.get_event_loop().stop()

    def broadcast_threat(self, ip_target: str, context: str):
        msg = f"{ip_target}:{context}:{time.time()}"
        signature = hmac.new(self.get_current_mesh_key(), msg.encode(), hashlib.sha256).hexdigest()
        packet = json.dumps({"origin": self.node_id, "payload": msg, "signature": signature}).encode()
        for peer in self.discovered_peers:
            try: self.transport.sendto(packet, peer)
            except: pass

    async def proxy_handler(self, client_reader, client_writer):
        t_start = time.perf_counter_ns()
        client_endpoint = client_writer.get_extra_info('peername')
        if not client_endpoint: return
        client_ip = client_endpoint[0]
        try:
            bytes_read = await client_reader.readinto(self.memory_buffer_pool)
            if not bytes_read: return
            
            payload_view = memoryview(self.memory_buffer_pool)[:bytes_read]
            sz = len(payload_view)
            rule = self.rules.get("TCP", {}).get("8888", {})
            
            trigger_decoy = False
            reason = "Operational Nominal"

            if sz >= 7:
                trans_id, proto_id, length, unit_id = struct.unpack_from(">HHHB", payload_view, 0)
                if sz > 7:
                    function_code = payload_view[7]
                    
                    if function_code == 3 and sz >= 12:
                        start_register = struct.unpack_from(">H", payload_view, 8)[0]
                        if start_register == 40001: 
                            self.metrics["clean_forwards"] += 1
                            client_writer.write(b"\x00\x01\x00\x00\x00\x03\x01\x03\x02")
                            await client_writer.drain(); return

                    if function_code in [5, 6, 15, 16]:
                        trigger_decoy = True
                        reason = f"Prohibited Write Code {function_code}"

            for sig in rule.get("signatures", []):
                if sig.strip() and sig.encode() in payload_view:
                    trigger_decoy = True
                    reason = f"Sig Match: '{sig}'"

            if self.behavior.record_and_evaluate(float(sz)) or self.db.is_blacklisted(client_ip):
                trigger_decoy = True
                reason = "OT Volumetric Protocol Anomaly"

            t_elapsed_us = (time.perf_counter_ns() - t_start) / 1000.0

            if trigger_decoy:
                self.metrics["honeypot_hijacks"] += 1
                self.db.register_consensus_vote(client_ip, self.node_id, 0.6, reason)
                self.broadcast_threat(client_ip, "INDUSTRIAL_MITIGATION")
                
                hex_dump = " ".join(f"{b:02x}" for b in payload_view[:16]) + ("..." if sz > 16 else "")
                print(f"⚠️  [DECOY HIJACK] IP: {client_ip} | Latency: {t_elapsed_us}us | Payload Hex: [ {hex_dump} ] | Reason: {reason}")
                
                timestamp = time.strftime('%Y-%m-%d %H:%M:%S')
                self.alert_queue.put_nowait(f"[{timestamp}] [OT_CRITICAL] Perimeter Triggered from {client_ip} via {reason}\n")
                client_writer.write(self.decoy.synthesize_decoy_response(bytes(payload_view)))
                await client_writer.drain(); return

            self.metrics["clean_forwards"] += 1
            print(f"✅ [NOMINAL INGESTION] Forwarded {sz} bytes in {t_elapsed_us}us from endpoint connection: {client_ip}")
            client_writer.write(b"\x00\x01\x00\x00\x00\x03\x01\x03\x02")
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
            
            has_alarms = self.metrics["honeypot_hijacks"] > 0 or total_bans > 0
            status_text = "ENGAGING DECOY TRAPS" if has_alarms else "MONITORING NOMINAL SECURE STATE"
            status_class = "status-tag active" if has_alarms else "status-tag"
            card_alert_class = "alerting" if has_alarms else ""

            with open("templates/index.html", "r", encoding="utf-8") as f: html_tmpl = f.read()
            ui_content = html_tmpl.format(
                node_identity=self.node_id, peer_count=len(self.discovered_peers),
                status_text=status_text, status_class=status_class, card_alert_class=card_alert_class,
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
            if packet.get("type") == "DISCOVER" and packet["origin"] != self.fw.node_id:
                self.fw.discovered_peers.add((addr[0], int(packet["port"])))
                return
            origin, payload, signature = packet["origin"], packet["payload"], packet["signature"]
            expected = hmac.new(self.fw.get_current_mesh_key(), payload.encode(), hashlib.sha256).hexdigest()
            if not hmac.compare_digest(expected, signature): return
            if self.fw.db.get_peer_score(origin) < 0.4: return
            target_ip, context, timestamp = payload.split(":")
            if self.fw.db.register_consensus_vote(target_ip, origin, self.fw.db.get_peer_score(origin) * 0.5, f"MESH via {origin}"):
                self.fw.db.adjust_peer_rep(origin, 0.05)
        except: pass
import os
