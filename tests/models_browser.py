"""Isolated browser smoke test. Does not alter the user's observer or pause file."""
from http.server import HTTPServer
from pathlib import Path
import sys
import tempfile
from threading import Thread
from unittest.mock import patch

from playwright.sync_api import sync_playwright

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from audit import observer, watch


def check(page, url):
    errors = []
    page.on('pageerror',lambda exc: errors.append(str(exc)))
    page.goto(url+'/models')
    page.set_default_timeout(6000)
    page.get_by_role('button',name='Pausar vigilancia y experimentos').click()
    page.get_by_role('button',name='Reanudar vigilancia').click()
    page.get_by_role('button',name='Pausar vigilancia y experimentos').wait_for()
    assert not watch.snapshot(observer.folder())['paused']
    assert page.request.post(url+'/models/pause',data={'paused':True}).status==403
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    for k,v in [('project','Documentalia'),('task','implementacion'),('risk','alto')]:
        page.select_option('#simulador select[name='+k+']',v)
    page.click('#simulador button')
    page.wait_for_selector('#detalle-simulacion li')
    assert 'Opus' in page.inner_text('#detalle-simulacion')
    page.select_option('#simulador select[name=failures]','2+')
    page.click('#simulador button')
    page.wait_for_selector('#resultado.warn')
    assert not errors,errors


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp, patch.object(observer,'folder',return_value=Path(tmp)), \
            patch.object(watch.knowledge,'folder',return_value=Path(tmp)), \
            patch.object(watch,'fetch',return_value=['sample']), patch.object(watch,'version',return_value='1.0.0'), \
            HTTPServer(('127.0.0.1',0),observer.Local) as web, sync_playwright() as pw:
        watch.collect(Path(tmp),notify=False)
        Thread(target=web.serve_forever,daemon=True).start()
        try:
            browser = pw.chromium.launch(channel='msedge',headless=True)
            for width in (390,1280):
                page = browser.new_page(viewport=dict(width=width,height=840))
                check(page,'http://127.0.0.1:%d'%web.server_port)
                page.close()
            browser.close()
            print('Centro de modelos OK')
        finally:
            web.shutdown()
