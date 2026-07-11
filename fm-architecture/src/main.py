import asyncio
from database import ProductionStateDB
from analyzer import PersistentBehavioralAnalyzer
from decoy import MetamorphicDecoyEngine
from networking import CognitiveProxyFirewall

if __name__ == '__main__':
    db = ProductionStateDB()
    behavior = PersistentBehavioralAnalyzer(db.conn)
    decoy = MetamorphicDecoyEngine()
    firewall = CognitiveProxyFirewall(db, behavior, decoy)
    asyncio.run(firewall.start())
