import sys
from playwright.sync_api import sync_playwright

SECTORS = ('default', 'neon_viaduct', 'chester_ns')

def run_smoke(base_url='http://127.0.0.1:8091', project='sky_mmo'):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page()
        for sec in SECTORS:
            qs = f'?project={project}' + ('' if sec == 'default' else f'&map={sec}')
            page.goto(f'{base_url}/simmra_fighter_cockpit.html{qs}', wait_until='domcontentloaded')
            page.wait_for_timeout(400)
            page.keyboard.press('p')
            page.locator('button', has_text='Assets').click()
            drops = page.locator('button', has_text='Drop')
            if drops.count() > 0:
                drops.first.click()
                page.wait_for_timeout(300)
            save_btn = page.locator('button', has_text='Save').first
            save_btn.click()
            page.wait_for_timeout(500)
            label = save_btn.inner_text()
            assert not label.startswith('Err '), f'{sec}: {label}'
            page.reload(wait_until='domcontentloaded')
            page.wait_for_timeout(300)
            print(f'{sec}: {label}')
        page.goto(f'{base_url}/spatial_storyboard_studio.html', wait_until='domcontentloaded')
        page.wait_for_timeout(300)
        page.keyboard.press('Alt+b')
        page.wait_for_timeout(200)
        assert page.locator('button', has_text='Sync Assets (GLB)').count() >= 1
        browser.close()

if __name__ == '__main__':
    run_smoke(sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8091')
