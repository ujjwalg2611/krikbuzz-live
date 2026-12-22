"""Measure actual WebSocket deliveries and reconnect replay against any HTTP URL."""
import argparse
import asyncio
import json
import time
from datetime import datetime
import httpx
import websockets

async def main(base, clients, count):
    base=base.rstrip('/'); wsbase=base.replace('https://','wss://',1).replace('http://','ws://',1)
    async with httpx.AsyncClient(trust_env=False, timeout=15) as http:
        seq=(await http.get(base+'/api/matches/demo')).json()['seq']
        async def connect(since): return await websockets.connect(wsbase+f'/ws?matchId=demo&since={since}',proxy=None,open_timeout=15)
        peers=await asyncio.gather(*(connect(seq) for _ in range(clients)))
        async def wait_ready(ws):
            received=[]
            while True:
                event=json.loads(await asyncio.wait_for(ws.recv(),15))
                if event['type']=='ready': return event['seq'],received
                if event['type']=='ball':received.append(event['seq'])
        try:
            ready=await asyncio.gather(*(wait_ready(p) for p in peers)); barrier=max(x[0] for x in ready)
            async def read(ws):
                samples={}
                while len(samples)<count:
                    event=json.loads(await asyncio.wait_for(ws.recv(),15))
                    if event['type']=='ball' and event['seq']>barrier:
                        samples[event['seq']]=max(0,(time.time()-datetime.fromisoformat(event['timestamp']).timestamp())*1000)
                return samples
            result=await asyncio.gather(*(read(p) for p in peers)); keys=set(result[0]); assert all(set(x)==keys for x in result),'sequence mismatch'
            latencies=[v for x in result for v in x.values()]; assert max(latencies)<1000,'delivery exceeded 1 second'
            last=max(keys); await peers[0].close()
            # Wait for two more balls on the other clients, then reconnect from last received sequence.
            seen=[]
            while len(seen)<2:
                e=json.loads(await asyncio.wait_for(peers[1].recv(),15))
                if e['type']=='ball' and e['seq']>last: seen.append(e['seq'])
            replacement=await connect(last); high, replay=await wait_ready(replacement); await replacement.close()
            assert replay==list(range(last+1,high+1)), 'replay gap or misordering'
            print(json.dumps({'clients':clients,'ballsPerClient':count,'deliveries':len(latencies),'sequences':sorted(keys),'maxLatencyMs':round(max(latencies),2),'meanLatencyMs':round(sum(latencies)/len(latencies),2),'replayedSequences':replay,'passed':True},indent=2))
        finally: await asyncio.gather(*(p.close() for p in peers),return_exceptions=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--url',default='http://127.0.0.1:8000');parser.add_argument('--clients',type=int,default=50);parser.add_argument('--balls',type=int,default=3);a=parser.parse_args();asyncio.run(main(a.url,a.clients,a.balls))
