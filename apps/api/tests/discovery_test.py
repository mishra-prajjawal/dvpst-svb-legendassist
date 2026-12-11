"""A discovered excerpt gives a source route and can never approve a document."""
import asyncio
import json
import os
from dataclasses import replace
from uuid import uuid4

import httpx

from app.main import create_app
from app.providers import CONTENTS_URL, RESPONSES_URL, SEARCH_URL
from app.settings import ProviderSettings, Settings


async def main():
    urls = {
        'https://issuer.example/application': 'Download the current academic record from the registrar portal.',
        'https://issuer.example/final': 'Request an official transcript from the registrar for direct delivery.',
        'https://recipient.example/application': 'Upload an unofficial academic record during application review.',
        'https://recipient.example/final': 'After accepting an offer, request official verification of degree conferral.',
    }
    calls = []

    def payload(body):
        return httpx.Response(200, stream=httpx.ByteStream(json.dumps(body).encode()))

    def fake(request):
        assert all(word not in request.content.decode() for word in ("private-canary", "academic_status", "qualification_level"))
        endpoint = str(request.url)
        body = json.loads(request.content)
        calls.append(endpoint)
        if endpoint == SEARCH_URL:
            host, = body['includeDomains']
            stage = 'application' if 'academic records' in body['query'] else 'final'
            if host == 'issuer.example' and stage == 'application':
                # The approved form still wins when the index only lists a generic department page.
                return payload({'results': [{'url': 'https://issuer.example/department'}]})
            return payload({'results': [{'url': f'https://{host}.invalid/{stage}'},
                                        {'url': f'https://{host}/{stage}'}]})
        if endpoint == CONTENTS_URL:
            url, = body['urls']
            return payload({'results': [{'url': url, 'text': urls[url]}],
                            'statuses': [{'id': url, 'status': 'success', 'source': 'crawled'}]})
        assert endpoint == RESPONSES_URL
        prompt = json.loads(body['input'])
        assert body['model'] == 'gpt-6-luna' and body['store'] is False and not prompt['review_anchors']
        # Even an exact passage classified as acceptance is only discovery evidence.
        candidate = {'kind': 'accept', 'meaning': 'COMPLETION', 'passage': prompt['public_policy']}
        return payload({'status': 'completed', 'output': [{'type': 'message', 'content': [
            {'type': 'output_text', 'text': json.dumps({'rules': [candidate]})}]}]})

    loaded = Settings.load()
    settings = replace(loaded, providers=ProviderSettings('fake-exa', 'fake-openai', 'gpt-6-luna', 500_000, 30, 120_000))
    app = create_app(settings, provider_transport=httpx.MockTransport(fake))
    async with app.router.lifespan_context(app), httpx.AsyncClient(
        transport=httpx.ASGITransport(app), base_url=settings.origins[0], headers={'Origin': settings.origins[0]},
    ) as client:
        auth = await client.post('/v1/auth/login', json={'username': 'testuser', 'password': os.environ['TEST_PASSWORD']})
        auth.raise_for_status()
        client.headers['Authorization'] = 'Bearer ' + auth.json()['token']

        async def check(stage, expected_url):
            start = await client.post('/v1/jobs', headers={'Idempotency-Key': 'private-canary-' + str(uuid4())}, json={
                'source_institution_id': '00000000-0000-0000-0009-000000000901',
                'destination_institution_id': '00000000-0000-0000-0009-000000000902',
                'academic_status': 'COMPLETION_CONFIRMED', 'stage': stage,
            })
            start.raise_for_status()
            for _ in range(100):
                result = await client.get('/v1/jobs/' + start.json()['job_id'])
                result.raise_for_status()
                if result.json()['state'] in ('QUEUED', 'RUNNING'):
                    await asyncio.sleep(0.05)
                    continue
                assert result.json()['state'] == 'COMPLETED', result.json()['state']
                plan = result.json()['plan']
                assert plan['outcome'] == 'ASK_ADMISSIONS' and plan['document'] is None
                assert plan['primaryAction'] == {'kind': 'OPEN_REQUIREMENTS', 'url': expected_url}
                assert len(plan['steps']) == len(plan['evidence']) == 2
                assert plan['steps'][0]['evidenceIds'] == [plan['evidence'][0]['id']]
                assert plan['steps'][0]['detail'] == urls[expected_url], (plan['steps'], plan['evidence'])
                return
            raise AssertionError('Discovery job did not complete')

        await check('APPLICATION', 'https://recipient.example/application')
        await check('APPLICATION', 'https://recipient.example/application')
        assert len(calls) == 6
        await check('FINAL_DOCUMENTS', 'https://recipient.example/final')
        assert len(calls) == 12
    print('Stage-specific source discovery, exact excerpts, off-host filtering, warm reuse and no approval passed')


asyncio.run(main())
