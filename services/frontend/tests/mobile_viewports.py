"""Verifica o layout compartilhado com dados fictícios, sem backend."""
import argparse
import json
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


USER = {"id": 1, "name": "Operador fictício", "email": "campo@example.test",
        "is_active": True, "role": "operador"}
CAMERA = {"id": 1, "device_id": "esp32_demo", "name": "Câmera de exemplo",
          "is_active": True, "camera_type": "esp32", "latitude": -8.06,
          "longitude": -34.88, "bairro": "Bairro Modelo"}
DETECTION = {"id": "11111111-1111-4111-8111-111111111111", "camera_id": 1,
             "timestamp": "2026-09-28T08:42:00-03:00", "status": "CONFIRMADO",
             "logradouro": "Rua Exemplo", "bairro": "Bairro Modelo",
             "latitude": -8.06, "longitude": -34.88, "waste_type": "Entulho"}
RESPONSES = {
    "/auth/me": USER,
    "/cameras/": [CAMERA],
    "/cameras/1/latest-image": {"camera_id": 1, "image_url": None},
    "/detections/search": {"items": [DETECTION], "total": 1, "skip": 0, "limit": 10},
    "/detections/filter-options": {"bairros": ["Bairro Modelo"], "logradouros": ["Rua Exemplo"]},
    "/notifications/": {"items": [], "unread_count": 0, "total": 0},
    "/notifications/summary": {"unread_count": 0, "since_last_login": 0, "by_rpa": {}},
    "/notifications/stream-ticket": {"ticket": "fixture"},
}
PAGES = {"/detections": "Rua Exemplo", "/cameras": "Câmera de exemplo"}


def new_page(browser, url, width, height):
    page = browser.new_page(viewport={"width": width, "height": height})
    user = json.dumps(USER, ensure_ascii=True)
    page.add_init_script(f"""
        localStorage.setItem("@Saira:token", "viewport-fixture");
        localStorage.setItem("@Saira:user", JSON.stringify({user}));
    """)
    origin = urlsplit(url).netloc

    def route_request(route):
        request = urlsplit(route.request.url)
        if request.netloc != origin:
            route.abort()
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
    for label in ("Ocorrências", "Câmeras", "Menu"):
        target = nav.get_by_role("button", name=label, exact=True).bounding_box()
        assert target["width"] >= 44 and target["height"] >= 44, label


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:4173")
    parser.add_argument("--channel", help="Canal local do Chromium, por exemplo chrome")
    parser.add_argument("--capturas", type=Path, help="Diretório opcional para imagens fictícias")
    parser.add_argument("--somente-capturas", action="store_true", help="Captura a referência anterior")
    args = parser.parse_args()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=args.channel)
        for width, height in ((390, 844), (1440, 900), (360, 800), (430, 932)):
            page = new_page(browser, args.url, width, height)
            for path, marker in PAGES.items():
                page.goto(args.url.rstrip("/") + path)
                page.get_by_text(marker, exact=True).first.wait_for(state="visible")
                if args.capturas and width in (390, 1440):
                    args.capturas.mkdir(parents=True, exist_ok=True)
                    page.screenshot(path=args.capturas / f"{path[1:]}-{width}x{height}.png")
                if not args.somente_capturas:
                    check_layout(page, width)
                print(f"{width}x{height} {path} OK")
            if width < 768 and not args.somente_capturas:
                nav = page.get_by_role("navigation", name="Navegação móvel")
                nav.get_by_role("button", name="Ocorrências").click()
                expect(page.get_by_text("Rua Exemplo", exact=True).first).to_be_visible()
                nav.get_by_role("button", name="Menu").click()
                expect(nav.get_by_role("button", name="Trocar senha")).to_be_visible()
                page.keyboard.press("Escape")
                expect(nav.get_by_role("button", name="Trocar senha")).to_be_hidden()
            page.close()
        browser.close()


if __name__ == "__main__":
    main()
