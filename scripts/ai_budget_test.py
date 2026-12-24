"""Deterministic AI cache/budget benchmark. Uses only a local mocked provider."""
import asyncio
import json
import os
import random
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import httpx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.ai import AI
from app.engine import initial_state,next_delivery,public_state
from app.store import Store

async def main():
    calls=[]
    def handler(request):
        payload=json.loads(request.content)
        choices=json.loads(payload['messages'][1]['content'])['allowed_choices']
        choice='012' if '012' in choices else next(iter(choices))
        calls.append(choice)
        return httpx.Response(200,json={'choices':[{'message':{'content':json.dumps({'choice':choice})},'finish_reason':'stop'}]})

    with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, {
        'LLM_API_KEY':'local-mock-only',
        'LLM_BASE_URL':'https://api.groq.com/openai/v1',
        'LLM_MODEL':'openai/gpt-oss-20b',
        # Compress a warmup that would span several minutes in production.
        'LLM_MAX_REQUESTS_PER_MINUTE':'30',
        'LLM_MAX_REQUESTS_PER_DAY':'80',
    }):
        path=str(Path(d)/'budget.sqlite3')
        store=Store(path)
        ai=AI(store)
        await ai.client.aclose()
        ai.client=httpx.AsyncClient(transport=httpx.MockTransport(handler))
        try:
            for outcome in ('0','1','2','3','4','6','W','WD','NB'):
                _,ball=next_delivery(initial_state(),outcome)
                assert (await ai.commentary(ball))[1]=='llm'
            # Each summary context is built from actual simulated deliveries.
            for outcomes in (['0'],['6'],['W']*4):
                state=initial_state()
                for outcome in outcomes:
                    state,_=next_delivery(state,outcome)
                await ai.highlights(public_state(state)['score'])
            assert len(calls)==12
        finally:
            await ai.client.aclose()
            store.conn.close()
        store=Store(path)
        ai=AI(store)
        await ai.client.aclose()
        ai.client=httpx.AsyncClient(transport=httpx.MockTransport(handler))
        random.seed(20261224)
        summaries=0
        try:
            state=initial_state()
            for _ in range(1000):
                state,ball=next_delivery(state)
                line,source=await ai.commentary(ball)
                assert line in ai.commentary_options(ball)
                assert source=='llm cached'
                if ball['inningsEnded']:
                    highlights=await ai.highlights(ball['score']['score'])
                    assert sorted(highlights)==sorted(ai.summary(ball['score']['score']))
                    summaries+=1
            metrics=ai.status()
            assert len(calls)==12 and metrics['requests']==0
            assert metrics['requestsInLast24Hours']==12 and metrics['budgetPersistent']
            print(json.dumps({
                'provider':'mock HTTP transport (no real AI requests)',
                'warmupProviderCalls':len(calls),'cacheEntries':metrics['cacheEntries'],
                'simulatedDeliveriesAfterRestart':1000,'inningsSummaries':summaries,
                'additionalProviderCallsAfterRestart':metrics['requests'],
                'cacheHitsAfterRestart':metrics['cacheHits'],
                'persistedQuotaReservations':metrics['requestsInLast24Hours'],
                'passed':True,
            },indent=2))
        finally:
            await ai.client.aclose()
            store.conn.close()

if __name__=='__main__':
    asyncio.run(main())
