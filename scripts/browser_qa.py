"""Optional browser regression suite; runs against an isolated local DB, no Groq.

Install: python -m pip install playwright
          python -m playwright install chromium
Run:     python scripts/browser_qa.py
For a system Chromium: python scripts/browser_qa.py --chromium /usr/bin/chromium
"""
import argparse
import json
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
from playwright.sync_api import sync_playwright, expect


def main(chromium=None):
    root = Path(__file__).resolve().parents[1]
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    base = f'http://127.0.0.1:{port}'
    checks = []
    with tempfile.TemporaryDirectory() as tmp:
        env = {**os.environ, 'DATABASE_PATH': str(Path(tmp) / 'day4.sqlite3'),
               'BALL_INTERVAL': '0.35', 'ADMIN_EMAIL': '', 'ADMIN_PASSWORD': '',
               'LLM_API_KEY': ''}
        with open(Path(tmp) / 'server.log', 'w+') as logs:
            proc = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'app.main:app',
                                     '--host', '127.0.0.1', '--port', str(port), '--workers', '1'],
                                    cwd=root, env=env, stdout=logs, stderr=subprocess.STDOUT)
            try:
                for _ in range(100):
                    try:
                        if httpx.get(base + '/api/health', timeout=1, trust_env=False).status_code == 200:
                            break
                    except httpx.HTTPError:
                        pass
                    time.sleep(0.1)
                else:
                    raise RuntimeError('Local QA server did not start')
                with sync_playwright() as p:
                    browser = p.chromium.launch(executable_path=chromium, headless=True,
                                                args=['--no-sandbox'])
                    context = browser.new_context(viewport={'width': 390, 'height': 844},
                                                  reduced_motion='reduce')
                    page = context.new_page()
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.goto(base)
                    expect(page.locator('#connection')).to_have_class('connection connected')
                    expect(page.locator('#seqLabel')).to_contain_text('Ball #')
                    checks.append('live connection + scoreboard')

                    for width in (320, 390, 768, 1280):
                        page.set_viewport_size({'width': width, 'height': 844})
                        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'), f'horizontal overflow at {width}px'
                    checks.append('no horizontal overflow at 320/390/768/1280 px')
                    page.set_viewport_size({'width': 390, 'height': 844})
                    page.locator('.mobile-nav [data-jump=predictions]').click()
                    expect(page.locator('#predictions')).to_be_in_viewport()
                    page.locator('.mobile-nav [data-jump=main]').click()
                    page.locator('#feedTab').focus()
                    page.keyboard.press('ArrowRight')
                    expect(page.locator('#scoreTab')).to_be_focused()
                    expect(page.locator('#scorePane')).to_be_visible()
                    page.keyboard.press('ArrowRight')
                    expect(page.locator('#summaryPane')).to_be_visible()
                    page.keyboard.press('Home')
                    expect(page.locator('#feedTab')).to_be_focused()
                    checks.append('mobile navigation + keyboard tabs')

                    expect(page.locator('#moreFeed')).to_be_visible(timeout=18000)
                    assert page.locator('#feed article').count() <= 12
                    page.locator('#moreFeed').click()
                    expect(page.locator('#moreFeed')).to_have_attribute('aria-expanded', 'true')
                    assert page.locator('#feed article').count() > 12
                    page.locator('#moreFeed').click()
                    assert page.locator('#feed article').count() <= 12
                    checks.append('bounded feed and show-more')

                    page.locator('#authBtn').click()
                    page.locator('#signupMode').click()
                    page.locator('#authName').fill('QA Fan')
                    page.locator('#authEmail').fill('qa-' + secrets.token_hex(8) + '@example.test')
                    page.locator('#authPassword').fill(secrets.token_urlsafe(24))
                    page.locator('#authSubmit').click()
                    expect(page.locator('#authBtn')).to_contain_text('Sign out')
                    # Avoid racing the next-over boundary in the accelerated demo:
                    # try at most three times, only when a selection is available.
                    for _ in range(3):
                        page.locator('[data-bucket="6-10"]').click()
                        page.locator('#predictBtn').click()
                        try:
                            expect(page.locator('#myPredictions')).to_contain_text('6-10', timeout=2500)
                            break
                        except AssertionError:
                            continue
                    else:
                        raise AssertionError('Prediction UI never recorded a prediction')
                    page.locator('#chatText').fill('Great batting, go team!')
                    page.locator('#chatForm button').click()
                    expect(page.locator('#chatMessages')).to_contain_text('Great batting, go team!')
                    page.locator('#chatText').fill('You are an idiot')
                    page.locator('#chatForm button').click()
                    expect(page.locator('#chatStatus')).to_contain_text('blocked')
                    page.locator('[data-question="Who is the top scorer?"]').click()
                    expect(page.locator('#answer')).to_contain_text('local grounded')
                    checks.append('signup, prediction, clean chat, abuse block, grounded answer (no LLM)')

                    before = int(page.locator('#seqLabel').inner_text().split('#')[1])
                    context.set_offline(True)
                    expect(page.locator('#connection')).to_have_class('connection offline')
                    expect(page.locator('#offlineNotice')).to_be_visible()
                    time.sleep(1.5)
                    context.set_offline(False)
                    expect(page.locator('#connection')).to_have_class('connection connected', timeout=15000)
                    page.wait_for_function("(seq) => Number(document.querySelector('#seqLabel').textContent.split('#')[1]) > seq", arg=before)
                    expect(page.locator('#offlineNotice')).to_be_hidden()
                    checks.append('offline status + automatic catch-up')
                    # The same-origin PWA must have installed its offline shell.
                    page.wait_for_function('navigator.serviceWorker.controller !== null', timeout=15000)
                    context.set_offline(True)
                    page.reload(wait_until='domcontentloaded')
                    expect(page.locator('#seqLabel')).to_contain_text('Ball #')
                    expect(page.locator('#offlineNotice')).to_be_visible()
                    context.set_offline(False)
                    expect(page.locator('#connection')).to_have_class('connection connected', timeout=15000)
                    checks.append('offline reload restores cached scorecard')
                    assert not errors, errors
                    checks.append('no uncaught browser JavaScript errors')
                    browser.close()
            finally:
                proc.terminate()
                try:
                    proc.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
    print(json.dumps({'passed': True, 'checks': checks}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--chromium')
    main(parser.parse_args().chromium)
