"""Motivo da rejeição em lista: diálogo de rejeitar e detalhe da ocorrência (desktop).

Com dados fictícios, sem backend. Segura que:
  - ao rejeitar aparece a lista de motivo, opcional e de escolha única;
  - rejeitar sem motivo manda o pedido como antes (sem o campo);
  - o motivo escolhido vai no pedido (`rejection_reason`);
  - confirmar e marcar indeterminado não mostram a lista;
  - a ocorrência rejeitada mostra o motivo no detalhe.

Roda dentro de `mobile_viewports.py` (é o que o CI chama) ou sozinho:
    python tests/rejection_reason.py [--url http://127.0.0.1:4173] [--capturas DIR]
"""
import argparse
import json
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

PENDING = {"id": "22222222-2222-4222-8222-222222222222", "camera_id": 1,
           "timestamp": "2026-12-05T09:10:00-03:00", "status": "Pendente",
           "logradouro": "Rua Pendente", "bairro": "Bairro Modelo",
           "latitude": -8.06, "longitude": -34.88, "waste_type": "Entulho",
           "image_url": "/fixture/evidencia.svg", "rpa": "RPA 6"}
REJECTED = {**PENDING, "id": "33333333-3333-4333-8333-333333333333",
            "status": "Rejeitado", "logradouro": "Rua Rejeitada",
            "rejection_reason": "conteiner", "validity_comment": "descarte regular"}
OLD_REJECTED = {**PENDING, "id": "44444444-4444-4444-8444-444444444444",
                "status": "Rejeitado", "logradouro": "Rua Antiga"}
REASONS = ["Descarte no contêiner", "Catador ou manuseio", "Não houve descarte",
           "Coleta oficial", "Outro"]


def _open_detail(page, street):
    row = page.locator("tr").filter(has_text=street)
    row.locator("button").first.click()  # o olho: "Visualizar ocorrência"
    expect(page.get_by_role("heading", name="Informações da ocorrência")).to_be_visible()


def _open_dialog(page, street, action):
    _open_detail(page, street)
    page.get_by_role("button", name=action, exact=True).click()


def check(browser, url, new_page, capturas=None):
    page = new_page(browser, url, 1440, 900)
    sent = []

    def search(route):
        items = [PENDING, REJECTED, OLD_REJECTED]
        route.fulfill(json={"items": items, "total": len(items), "skip": 0, "limit": 10})

    def classify(route):
        body = json.loads(route.request.post_data)
        sent.append(body)
        route.fulfill(json={**PENDING, **body})

    page.route("**/api/v1/detections/search*", search)
    page.route("**/api/v1/detections/*/classify", classify)
    page.goto(url + "/detections")
    expect(page.get_by_text("Rua Pendente", exact=True).first).to_be_visible()

    # 1. Rejeitar: a lista aparece, com os cinco motivos e nenhum marcado.
    _open_dialog(page, "Rua Pendente", "Rejeitar")
    group = page.get_by_role("radiogroup", name="Motivo da rejeição (opcional)")
    expect(group).to_be_visible()
    assert [r.inner_text() for r in group.get_by_role("radio").all()] == REASONS
    expect(group.get_by_role("radio", checked=True)).to_have_count(0)
    assert page.evaluate("document.documentElement.scrollWidth") == 1440
    if capturas:
        capturas.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(capturas / "rejeitar-sem-motivo-1440x900.png"))

    # 2. Sem motivo, o pedido é o de antes.
    submit = page.get_by_role("button", name="Rejeitar", exact=True)
    submit.click()
    expect(group).to_be_hidden()
    assert sent == [{"status": "Rejeitado"}], sent

    # 3. Escolha única; clicar de novo desmarca; o escolhido vai no pedido.
    _open_dialog(page, "Rua Pendente", "Rejeitar")
    group.get_by_role("radio", name="Catador ou manuseio").click()
    group.get_by_role("radio", name="Descarte no contêiner").click()
    expect(group.get_by_role("radio", checked=True)).to_have_count(1)
    expect(group.get_by_role("radio", name="Descarte no contêiner")).to_have_attribute("aria-checked", "true")
    group.get_by_role("radio", name="Descarte no contêiner").click()
    expect(group.get_by_role("radio", checked=True)).to_have_count(0)
    group.get_by_role("radio", name="Descarte no contêiner").click()
    expect(page.get_by_text("Houve descarte, mas dentro do contêiner ou da lixeira")).to_be_visible()
    page.get_by_placeholder("Ex: pedestre com sacola, não descarte").fill("no contêiner")
    if capturas:
        page.screenshot(path=str(capturas / "rejeitar-com-motivo-1440x900.png"))
    submit.click()
    expect(group).to_be_hidden()
    assert sent[-1] == {"status": "Rejeitado", "validity_comment": "no contêiner",
                        "rejection_reason": "conteiner"}, sent[-1]

    # 4. Confirmar e indeterminado não têm a lista, e o pedido não leva o campo.
    for action, button in (("Confirmar", "Confirmar ocorrência"),
                           ("Indeterminar", "Marcar como indeterminado")):
        _open_dialog(page, "Rua Pendente", action)
        expect(page.get_by_role("button", name=button, exact=True)).to_be_visible()
        expect(page.get_by_text("Motivo da rejeição")).to_have_count(0)
        page.get_by_role("button", name=button, exact=True).click()
        expect(page.get_by_role("button", name=button, exact=True)).to_be_hidden()
        assert "rejection_reason" not in sent[-1], sent[-1]

    # 5. O detalhe da rejeitada mostra o motivo; a rejeição antiga, sem motivo, não.
    _open_detail(page, "Rua Rejeitada")
    # junto do status, sem precisar rolar o detalhe
    expect(page.get_by_text("Motivo: Descarte no contêiner", exact=True)).to_be_in_viewport()
    if capturas:
        page.screenshot(path=str(capturas / "detalhe-rejeitada-1440x900.png"))
    page.keyboard.press("Escape")
    page.reload()
    expect(page.get_by_text("Rua Antiga", exact=True).first).to_be_visible()
    _open_detail(page, "Rua Antiga")
    expect(page.get_by_text("Rejeitado", exact=True).last).to_be_visible()
    expect(page.get_by_text("Motivo:")).to_have_count(0)
    page.close()
    print("1440x900 motivo da rejeicao OK")


def main():
    from mobile_viewports import new_page

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:4173")
    parser.add_argument("--channel", help="Canal local do Chromium, por exemplo chrome")
    parser.add_argument("--capturas", type=Path, help="Diretório opcional para imagens fictícias")
    args = parser.parse_args()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=args.channel)
        check(browser, args.url.rstrip("/"), new_page, args.capturas)
        browser.close()


if __name__ == "__main__":
    main()
