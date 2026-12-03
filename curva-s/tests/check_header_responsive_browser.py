"""Verifica a geometria do cabeçalho da aplicação em 15 larguras."""
import os
import socket
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright


WIDTHS = (320, 360, 390, 768, 980, 981, 1024, 1230, 1231, 1280, 1351, 1366, 1550, 1551, 1920)
GEOMETRY = """() => {
 const header = document.querySelector('.top').getBoundingClientRect();
 const controls = [...document.querySelectorAll('.top-left,.top-right,.top-right>*,.top-modules,.module-link')]
  .filter(element => element.getClientRects().length);
 const outside = controls.filter(element => {
  const rect = element.getBoundingClientRect();
  return rect.top < header.top - 1 || rect.bottom > header.bottom + 1 ||
    rect.left < header.left - 1 || rect.right > header.right + 1;
 });
 return {
  width: document.documentElement.scrollWidth,
  outside: outside.map(element => element.className || element.textContent),
  height: header.height,
  mobileBackground: getComputedStyle(document.querySelector('.pcm-mobile-link')).backgroundColor
 };
}"""


def check_header(origin):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=os.environ.get('CHROME_PATH', '/usr/bin/chromium'),
            args=['--no-sandbox', '--disable-dev-shm-usage'],
        )
        page = browser.new_page(viewport={'width': 1366, 'height': 900})
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        headers = {'Origin': origin}
        login = page.request.post(f'{origin}/api/login', headers=headers, data={
            'user': 'admin', 'password': 'admin-pass-2026',
        })
        assert login.ok, login.status
        long_name = 'Paulo Miranda com nome de exibição particularmente extenso'
        profile = page.request.post(f'{origin}/api/profile', headers=headers, data={'display': long_name})
        assert profile.ok, profile.status
        page.goto(f'{origin}/#finance')
        page.locator('.top').wait_for()
        page.locator('.profile-btn').click()
        page.locator('[data-action=theme]').click()
        assert page.locator('.top-user').text_content() == long_name
        for width in WIDTHS:
            page.set_viewport_size({'width': width, 'height': 900})
            page.evaluate('() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))')
            geometry = page.evaluate(GEOMETRY)
            assert not geometry['outside'] and geometry['width'] <= width + 1, (width, geometry)
            assert page.locator('.profile-btn').is_visible()
            assert page.locator('.pcm-mobile-link').is_visible()
            print(width, geometry)
        assert not errors, errors


if __name__ == '__main__':
    fixture = Path(__file__).with_name('qa_queue_server.py')
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        port = probe.getsockname()[1]
    with subprocess.Popen(
        [sys.executable, str(fixture), str(port)], stdout=subprocess.PIPE, text=True
    ) as server:
        try:
            assert server.stdout.readline().strip() == 'READY', 'O servidor de teste não iniciou.'
            check_header(f'http://127.0.0.1:{port}')
        finally:
            server.terminate()
