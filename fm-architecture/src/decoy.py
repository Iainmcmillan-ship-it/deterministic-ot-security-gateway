import hashlib, struct, random
class MetamorphicDecoyEngine:
    def synthesize_decoy_response(self, client_seed: bytes) -> bytes:
        mutation_seed = int(hashlib.md5(client_seed).hexdigest(), 16)
        random.seed(mutation_seed)
        trans_id = client_seed[:2] if len(client_seed) >= 2 else b'\x00\x00'
        fake_register_value = random.randint(180, 240) # Simulate standard temperature telemetry range
        payload = struct.pack(">HHHBBH", 
            struct.unpack(">H", trans_id)[0], 0, 5, 1, 3, fake_register_value
        )
        return payload
