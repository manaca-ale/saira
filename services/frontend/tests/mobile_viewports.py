"""Verifica o layout compartilhado com dados fictícios, sem backend."""
import argparse
import json
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from rejection_reason import check as check_rejection_reason


USER = {"id": 1, "name": "Operador fictício", "email": "campo@example.test",
        "is_active": True, "role": "operador"}
CAMERA = {"id": 1, "device_id": "esp32_demo", "name": "Câmera de exemplo",
          "is_active": True, "camera_type": "esp32", "latitude": -8.06,
          "longitude": -34.88, "bairro": "Bairro Modelo"}
DETECTION = {"id": "11111111-1111-4111-8111-111111111111", "camera_id": 1,
             "timestamp": "2026-09-28T08:42:00-03:00", "status": "CONFIRMADO",
             "logradouro": "Rua Exemplo", "bairro": "Bairro Modelo",
             "latitude": -8.06, "longitude": -34.88, "waste_type": "Entulho",
             "image_url": "/fixture/evidencia.svg", "rpa": "RPA 6"}
DETAIL_PATH = f"/detections/{DETECTION['id']}"
RESPONSES = {
    "/auth/me": USER,
    "/auth/login": {"access_token": "fixture"},
    "/cameras/": [CAMERA],
    "/cameras/status": [
        {"id": 1, "name": CAMERA["name"], "bairro": "Bairro Modelo",
         "state": "online", "checked_at": "2026-12-06T12:00:00-03:00"},
        {"id": 2, "name": "Câmera da praça", "state": "paused", "checked_at": None},
        {"id": 3, "name": "Câmera da avenida", "state": "offline", "checked_at": None},
        {"id": 4, "name": "Câmera do mercado", "state": "unknown", "checked_at": None},
    ],
    "/cameras/1/latest-image": {"camera_id": 1, "image_url": "/fixture/camera.svg",
                                "captured_at": "2026-12-05T10:00:00-03:00"},
    DETAIL_PATH: DETECTION,
    f"{DETAIL_PATH}/video": {"detection_id": DETECTION["id"], "status": "unavailable"},
    "/detections/search": {"items": [DETECTION], "total": 1, "skip": 0, "limit": 10},
    "/detections/filter-options": {"bairros": ["Bairro Modelo"], "logradouros": ["Rua Exemplo"]},
    "/notifications/": {"items": [], "unread_count": 0, "total": 0},
    "/notifications/summary": {"unread_count": 0, "since_last_login": 0, "by_rpa": {}},
    "/notifications/stream-ticket": {"ticket": "fixture"},
    "/dashboard/occurrences-by-month": [{"month": "2026-12", "count": 3}, {"month": "2026-11", "count": 5}],
    "/auth/password/token": {"email": USER["email"], "name": USER["name"], "purpose": "invite"},
}
PAGES = {"/detections": "Rua Exemplo", "/cameras": "Câmera de exemplo"}
MOBILE_PAGES = {"/resumo": "Confirmadas por mês", "/menu": "Trocar senha"}
MOBILE_REDIRECTS = {
    "/history": "/detections",
    "/history?start_date=2026-09-01&end_date=2026-09-30&sort=asc":
        "/detections?start_date=2026-09-01&end_date=2026-09-30",
    "/history?end_date=2026-09-30": "/detections?end_date=2026-09-30",
    "/indicadores": "/resumo",
    "/users": "/menu",
    "/settings/cameras": "/menu",
    "/settings": "/menu",
    "/settings/outra-rota": "/menu",
    "/rotulagem": "/menu",
}
MOBILE_TABS = ("Ocorrências", "Câmeras", "Resumo", "Menu")


def new_page(browser, url, width, height, *, signed_in=True):
    page = browser.new_page(viewport={"width": width, "height": height})
    page.set_default_timeout(8000)
    page.clock.set_fixed_time(datetime.fromisoformat("2026-12-06T12:00:00-03:00"))
    user = json.dumps(USER, ensure_ascii=True)
    if signed_in:
        page.add_init_script(f"""
            localStorage.setItem("@Saira:token", "viewport-fixture");
            localStorage.setItem("@Saira:user", JSON.stringify({user}));
        """)
    origin = urlsplit(url).netloc

    def route_request(route):
        request = urlsplit(route.request.url)
        if request.netloc != origin:
            route.abort()
        elif request.path.startswith("/fixture/"):
            route.fulfill(
                content_type="image/svg+xml",
                body='<svg xmlns="http://www.w3.org/2000/svg" width="640" height="360">'
                     '<rect width="640" height="360" fill="#cbd5e1"/>'
                     '<text x="45" y="185" font-size="28">Imagem fictícia de teste</text></svg>',
            )
        elif request.path.startswith("/api/v1/"):
            api_path = request.path.removeprefix("/api/v1")
            if api_path == "/notifications/stream":
                route.fulfill(content_type="text/event-stream", body=": fixture\n\n")
            elif api_path in RESPONSES:
                route.fulfill(json=RESPONSES[api_path])
            else:
                route.fulfill(status=404, json={"detail": "Rota ausente na fixture"})
        else:
            route.continue_()

    page.route("**/*", route_request)
    return page


def check_layout(page, width):
    main = page.locator("main")
    assert page.evaluate("document.documentElement.scrollWidth") == width
    if width >= 768:
        expect(page.get_by_role("navigation", name="Navegação móvel")).to_be_hidden()
        expect(page.get_by_role("button", name="Ocorrências", exact=True)).to_be_visible()
        assert abs(main.bounding_box()["x"] - 64) < 1, "Margem desktop mudou"
        return

    nav = page.get_by_role("navigation", name="Navegação móvel")
    expect(nav).to_be_visible()
    assert main.bounding_box()["x"] == 0, "A barra lateral ainda ocupa espaço no celular"
    assert main.bounding_box()["width"] == width
    assert main.evaluate("(el) => el.scrollWidth === el.clientWidth"), "Shell com rolagem lateral"
    assert main.bounding_box()["y"] + main.bounding_box()["height"] <= nav.bounding_box()["y"]
    for label in MOBILE_TABS:
        target = nav.get_by_role("link", name=label, exact=True).bounding_box()
        assert target["width"] >= 44 and target["height"] >= 44, label
    for target in main.locator("button:visible, a:visible, input:visible, select:visible").all():
        box = target.bounding_box()
        assert box["width"] >= 44 and box["height"] >= 44, target.inner_text()


def check_field_tasks(page, url, width, captures):
    requests = []
    page.on("request", lambda request: requests.append(urlsplit(request.url).path))
    nav = page.get_by_role("navigation", name="Navegação móvel")
    nav.get_by_role("link", name="Ocorrências").click()
    expect(page.get_by_text("Rua Exemplo", exact=True).first).to_be_visible()
    expect(page.get_by_text("Bairro Modelo · RPA 6", exact=True)).to_be_visible()
    # Direção B: a lista mostra a miniatura da evidência; o vídeo continua só sob demanda.
    assert not any(path.endswith("/video") for path in requests)
    page.get_by_role("button", name="Filtros", exact=True).click()
    page.get_by_label("RPA", exact=True).select_option("RPA 6")
    with page.expect_request(lambda request: "rpa=" in request.url) as filtered:
        page.get_by_role("button", name="Aplicar filtros").click()
    assert "RPA" in filtered.value.url
    card = page.get_by_role("link").filter(has_text="Rua Exemplo")
    card.click()
    expect(page.get_by_role("heading", name="Ocorrência", exact=True)).to_be_visible()
    expect(page.get_by_role("link", name="Como chegar")).to_have_attribute("href", re.compile(r"destination=-8"))
    expect(page.get_by_role("link", name="Ver no mapa")).to_have_attribute("href", re.compile(r"query=-8"))
    check_layout(page, width)
    page.context.grant_permissions(["clipboard-read", "clipboard-write"])
    page.get_by_role("button", name="Copiar link").click()
    expect(page.get_by_text("Link copiado.", exact=False)).to_be_visible()
    assert page.evaluate("navigator.clipboard.readText()") == f"{url}/detections?detection_id={DETECTION['id']}"
    assert not any(path.endswith("/video") for path in requests)
    page.get_by_role("button", name="Abrir foto").click()
    expect(page.get_by_role("img", name="Evidência da ocorrência")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.get_by_role("dialog")).to_be_hidden()
    if width == 390:
        page.route(
            f"**/api/v1{DETAIL_PATH}/video",
            lambda route: route.fulfill(json={
                "status": "available", "video_url": "/fixture/video.mp4",
            }),
            times=1,
        )
    page.get_by_role("button", name="Ver vídeo").click()
    if width == 390:
        video = page.locator("video")
        expect(video).to_have_attribute("src", "/fixture/video.mp4")
        expect(video).to_have_attribute("preload", "none")
        assert "/fixture/video.mp4" not in requests
    else:
        expect(page.get_by_text("Vídeo indisponível.")).to_be_visible()
    page.get_by_role("button", name="Voltar").click()
    expect(card).to_be_visible()
    assert "rpa=" in page.url
    if width == 390:
        page.route("**/api/v1/detections/search?**", lambda route: route.abort(), times=1)
        page.get_by_role("button", name="Pendentes", exact=True).click()
        expect(page.get_by_role("alert")).to_contain_text("Verifique a conexão.")
        page.get_by_role("button", name="Tentar novamente").click()
        expect(card).to_be_visible()
        assert "status=Pendente" in page.url

    nav.get_by_role("link", name="Câmeras").click()
    expect(page.get_by_text("No ar", exact=True).first).to_be_visible()
    expect(page.get_by_text("Pausada", exact=True).first).to_be_visible()
    offline = page.get_by_role("button", name="Abrir última imagem de Câmera da avenida")
    unknown = page.get_by_role("button", name="Abrir última imagem de Câmera do mercado")
    expect(offline.get_by_text("Sem comunicação", exact=True)).to_be_visible()
    expect(unknown.get_by_text("Sem leitura recente", exact=True)).to_be_visible()
    assert not any("latest-image" in path for path in requests)
    page.get_by_role("button", name="Abrir última imagem de Câmera de exemplo", exact=True).click()
    expect(page.get_by_role("img", name="Última imagem de Câmera de exemplo")).to_be_visible()
    expect(page.get_by_text("Registro da imagem:", exact=False)).to_be_visible()
    assert page.url == f"{url}/cameras"

    page.keyboard.press("Escape")

    nav.get_by_role("link", name="Resumo").click()
    expect(page.get_by_role("heading", name="Resumo", exact=True)).to_be_visible()
    expect(page.get_by_text("Último caso confirmado")).to_be_visible()
    date = page.get_by_text("28/09/2026, 08:42", exact=True)
    expect(date).to_be_visible()
    assert date.evaluate("(el) => el.scrollWidth <= el.clientWidth")

    nav.get_by_role("link", name="Menu").click()
    menu = page.locator("main")
    expect(menu.get_by_role("link", name="Trocar senha")).to_be_visible()
    expect(menu.get_by_text("No computador", exact=True)).to_have_count(0)
    for gone in ("Painel", "Histórico", "Indicadores", "Usuários"):
        expect(menu.get_by_role("link", name=gone)).to_have_count(0)
    menu.get_by_role("button", name="Notificações").click()
    drawer = page.get_by_role("region", name="Gaveta de notificações")
    expect(drawer.get_by_text("Nenhuma notificação")).to_be_visible()
    close_drawer = drawer.get_by_role("button", name="Fechar notificações")
    box = close_drawer.bounding_box()
    assert box["width"] >= 44 and box["height"] >= 44
    if captures and width == 390:
        page.screenshot(path=captures / "notificacoes-390x844.png", animations="disabled")
    close_drawer.click()
    expect(drawer).to_be_hidden()
    menu.get_by_role("button", name="Sair").click()
    expect(menu.get_by_role("button", name="Sair agora")).to_be_visible()
    menu.get_by_role("button", name="Cancelar").click()
    expect(menu.get_by_role("button", name="Sair agora")).to_have_count(0)


def check_mobile_journey(page, url, width):
    """Regressão de 06/12/2026: links do desktop abrem a tela de campo equivalente."""
    page.goto(url + "/dashboard")
    expect(page.get_by_role("heading", name="Resumo", exact=True)).to_be_visible()
    check_layout(page, width)
    for path, destination in MOBILE_REDIRECTS.items():
        page.goto(url + path)
        expect(page).to_have_url(url + destination)
        marker = {**PAGES, **MOBILE_PAGES}[urlsplit(destination).path]
        expect(page.get_by_text(marker, exact=True).first).to_be_visible()
        check_layout(page, width)
        print(f"{width}x{page.viewport_size['height']} {path} → {destination} OK")


def check_touch_targets(page, width, tela):
    """Telas sem a barra de baixo (login, convite, senha): sem rolagem lateral e todo alvo com 44 px."""
    assert page.evaluate("document.documentElement.scrollWidth") == width, f"{tela}: rolagem lateral"
    for target in page.locator("button:visible, a:visible, label:visible:has(input[type=checkbox]), "
                               "input:visible:not([type=checkbox]):not([type=hidden])").all():
        box = target.bounding_box()
        if box is None:
            continue
        nome = target.get_attribute("aria-label") or target.inner_text().strip()
        assert box["width"] >= 44 and box["height"] >= 44, f"{tela}: {nome!r} com {box['width']:.0f}x{box['height']:.0f}"


def check_reachable(page, locator, nome):
    """O alvo aparece na tela inteiro e por cima de tudo, rolando como uma pessoa rolaria."""
    vw, vh = page.viewport_size["width"], page.viewport_size["height"]
    page.mouse.move(vw / 2, vh / 2)
    for _ in range(12):
        box = locator.bounding_box()
        if box and box["y"] >= 0 and box["y"] + box["height"] <= vh:
            cx, cy = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
            if locator.evaluate("(el, [x, y]) => el.contains(document.elementFromPoint(x, y))", [cx, cy]):
                return
        page.mouse.wheel(0, 250)
        page.wait_for_timeout(120)
    raise AssertionError(f"login {vw}x{vh}: {nome} não aparece inteiro nem rolando")


def check_auth_screens(browser, url, width, height):
    """Regressão de 06/12/2026: alvos de toque das telas de entrada no celular."""
    page = new_page(browser, url, width, height, signed_in=False)
    page.goto(url + "/login")
    expect(page.get_by_role("button", name="Entrar", exact=True)).to_be_visible()
    check_touch_targets(page, width, "login")
    check_reachable(page, page.get_by_role("heading", name="Bem vindo ao SAIRA"), "o título")
    for nome in ("Esqueceu a senha?", "Entrar", "Solicite seu cadastro"):
        check_reachable(page, page.get_by_role("button", name=nome, exact=True), nome)
    # o nome acessível começa pelo texto alternativo do logo ("Conecta Recife Entrar com...")
    check_reachable(page, page.get_by_role("button", name="Entrar com Conecta Recife"), "Conecta Recife")
    page.mouse.wheel(0, -5000)
    for abrir, titulo in (("Esqueceu a senha?", "Recuperar Senha"), ("Solicite seu cadastro", "Solicitar Cadastro")):
        page.get_by_role("button", name=abrir, exact=True).click()
        janela = page.locator("form").filter(has=page.get_by_role("heading", name=titulo))
        expect(janela).to_be_visible()
        page.wait_for_timeout(600)  # animação de entrada da janela
        check_touch_targets(page, width, titulo)
        janela.get_by_role("button", name="Fechar", exact=True).click()
        expect(janela).to_be_hidden()
    page.goto(url + "/definir-senha#token=fixture")
    expect(page.get_by_text(USER["email"], exact=True)).to_be_visible()
    check_touch_targets(page, width, "convite")
    page.close()

    page = new_page(browser, url, width, height)
    page.goto(url + "/trocar-senha")
    expect(page.get_by_role("button", name="Salvar senha nova")).to_be_visible()
    check_touch_targets(page, width, "trocar senha")
    page.close()
    print(f"{width}x{height} telas de entrada OK")


def check_deep_link(browser, url):
    page = new_page(browser, url, 390, 844, signed_in=False)
    page.goto(f"{url}/detections?detection_id={DETECTION['id']}")
    expect(page).to_have_url(re.compile(r"/login\?next="))
    page.get_by_placeholder("seu@email.com", exact=True).first.fill(USER["email"])
    page.locator('input[type="password"]').fill("senha-ficticia")
    page.get_by_role("button", name="Entrar", exact=True).click()
    expect(page.get_by_role("heading", name="Ocorrência", exact=True)).to_be_visible()
    expect(page.get_by_role("button", name="Abrir foto")).to_be_visible()
    page.close()

    expired = new_page(browser, url, 390, 844)
    expired.route(f"**/api/v1{DETAIL_PATH}", lambda route: route.fulfill(status=401), times=1)
    expired.goto(f"{url}/detections?detection_id={DETECTION['id']}")
    expect(expired).to_have_url(re.compile(r"/login\?next=.*detection_id"))
    expired.close()


def check_desktop_rpa(page):
    """Regressão de 06/12/2026: a tabela mostra a RPA registrada, igual à lista de campo."""
    row = page.get_by_role("row").filter(has_text="Rua Exemplo")
    expect(row.get_by_role("cell", name=DETECTION["rpa"], exact=True)).to_be_visible()


def capture(page, path):
    page.evaluate("""async () => {
        await document.fonts.ready;
        await Promise.all(Array.from(document.querySelectorAll("main img"), img => img.decode().catch(() => {})));
    }""")
    page.screenshot(path=path, animations="disabled")


def capture_list_states(page, url, captures):
    search = "**/api/v1/detections/search?**"
    delayed = []
    page.route(search, lambda route: delayed.append(route), times=1)
    with page.expect_request(re.compile(r"/api/v1/detections/search\?")):
        page.goto(url + "/detections", wait_until="domcontentloaded")
    expect(page.get_by_role("status", name="Carregando ocorrências…")).to_be_visible()
    capture(page, captures / "ocorrencias-carregando-390x844.png")
    delayed[0].fulfill(json=RESPONSES["/detections/search"])

    payload = {"items": [], "total": 0, "skip": 0, "limit": 10}
    page.route(search, lambda route: route.fulfill(json=payload), times=1)
    page.goto(url + "/detections?status=Pendente")
    expect(page.get_by_text("Nenhuma ocorrência encontrada.")).to_be_visible()
    expect(page.get_by_role("button", name="Limpar filtros")).to_be_visible()
    capture(page, captures / "ocorrencias-vazio-390x844.png")

    page.route(search, lambda route: route.abort(), times=1)
    page.goto(url + "/detections")
    expect(page.get_by_role("alert")).to_contain_text("Verifique a conexão.")
    capture(page, captures / "ocorrencias-erro-390x844.png")
    page.get_by_role("button", name="Tentar novamente").click()
    expect(page.get_by_text("Rua Exemplo", exact=True)).to_be_visible()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:4173")
    parser.add_argument("--channel", help="Canal local do Chromium, por exemplo chrome")
    parser.add_argument("--capturas", type=Path, help="Diretório opcional para imagens fictícias")
    parser.add_argument("--somente-capturas", action="store_true", help="Captura a referência anterior")
    args = parser.parse_args()
    url = args.url.rstrip("/")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=args.channel)
        for width, height in ((390, 844), (1440, 900), (360, 800), (430, 932)):
            page = new_page(browser, url, width, height)
            for path, marker in ({**PAGES, **MOBILE_PAGES} if width < 768 else PAGES).items():
                page.goto(url + path)
                page.get_by_text(marker, exact=True).first.wait_for(state="visible")
                if args.capturas and width in (390, 1440):
                    args.capturas.mkdir(parents=True, exist_ok=True)
                    if path == "/resumo":
                        expect(page.get_by_text("Último caso confirmado")).to_be_visible()
                    capture(page, args.capturas / f"{path[1:]}-{width}x{height}.png")
                if not args.somente_capturas:
                    check_layout(page, width)
                    if width >= 768 and path == "/detections":
                        check_desktop_rpa(page)
                print(f"{width}x{height} {path} OK")
            if width < 768 and not args.somente_capturas:
                check_mobile_journey(page, url, width)
                check_field_tasks(page, url, width, args.capturas)
                check_auth_screens(browser, url, width, height)
            if width == 390 and args.capturas:
                page.goto(f"{url}/detections?detection_id={DETECTION['id']}")
                expect(page.get_by_role("button", name="Abrir foto")).to_be_visible()
                capture(page, args.capturas / "ocorrencia-390x844.png")
                if not args.somente_capturas:
                    capture_list_states(page, url, args.capturas)
            page.close()
        if not args.somente_capturas:
            check_deep_link(browser, url)
            check_rejection_reason(browser, url, new_page)  # diálogo de rejeitar (desktop)
            check_auth_screens(browser, url, 390, 664)  # celular com a barra do navegador aberta
        browser.close()


if __name__ == "__main__":
    main()
