"""Gera uma pagina de demonstracao por barbearia sem site proprio.

Uso: python gerar.py listas/tatuape.csv [--base https://seu-endereco.pages.dev]
"""
import argparse
import csv
import html
import pathlib
import re
import unicodedata
import urllib.parse

PASTA = pathlib.Path(__file__).resolve().parent
SAIDA = PASTA / "saida"
SEM_SITE_PROPRIO = ("instagram.com", "facebook.com", "linktr.ee", "wa.me", "whatsapp.com",
                    "booksy.com", "barb.page.link", "trinks.com", "appbarber", "cashbarber",
                    "bestbarbers", "avec.app")
MENSAGEM = ("Oi! Aqui é o Matheus, faço sites para barbearias. Vi a {nome} no Google Maps e "
            "{motivo}, então tomei a liberdade de montar uma demonstração: {link}\n"
            "É só um exemplo, com preços e fotos ilustrativos. Dá uma olhada? "
            "Se não tiver interesse, é só avisar que não escrevo mais.")


def slug(texto):
    limpo = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", limpo).strip("-")[:50] or "barbearia"


def celular(telefone):
    digitos = re.sub(r"\D", "", telefone)
    return "55" + digitos if len(digitos) == 11 and digitos[2] == "9" else ""


def dominio(site):
    return urllib.parse.urlparse(site if "//" in site else "//" + site).netloc.lower()


def sem_site(site):
    return not site or any(rede in dominio(site) for rede in SEM_SITE_PROPRIO)


def agenda_online(site):
    redes = ("instagram.com", "facebook.com", "linktr.ee", "wa.me", "whatsapp.com")
    return sem_site(site) and not any(rede in dominio(site) for rede in redes)


def nota(linha):
    try:
        estrelas = float(linha.get("review_rating") or 0)
        total = int(float(linha.get("review_count") or 0))
    except ValueError:
        return ""
    if estrelas < 4 or total < 5:
        return ""
    return f'<p class="nota"><b>★ {estrelas:.1f}</b> · {total} avaliações no Google</p>'.replace(".", ",", 1)


def pagina(modelo, linha):
    nome, telefone = linha["title"].strip(), linha.get("phone", "").strip()
    endereco, site = linha.get("address", "").strip(), linha.get("website", "").strip()
    numero = celular(telefone)
    if numero:
        texto = urllib.parse.quote("Olá! Vim pelo site e quero agendar um horário.")
        destino = f"https://wa.me/{numero}?text={texto}"
        principal = f'<a class="botao" href="{destino}">Agendar no WhatsApp</a>'
        flutuante = f'<a class="flutuante" href="{destino}">WhatsApp</a>'
    else:
        digitos = re.sub(r"\D", "", telefone)
        principal = f'<a class="botao" href="tel:+55{digitos}">Ligar para agendar</a>' if digitos else ""
        flutuante = ""
    if site.startswith(("http://", "https://")) and agenda_online(site):
        principal = f'<a class="botao" href="{html.escape(site)}" target="_blank" rel="noopener">Agendar online</a>'
    rede = ""
    if site.startswith(("http://", "https://")) and "instagram.com" in dominio(site):
        rede = f'<p><a href="{html.escape(site)}" target="_blank" rel="noopener">Instagram</a></p>'
    busca = urllib.parse.quote(f"{nome}, {endereco}")
    campos = {
        "nome": html.escape(nome),
        "telefone": html.escape(telefone),
        "endereco": html.escape(endereco),
        "mapa": f"https://www.google.com/maps/search/?api=1&amp;query={busca}",
        "nota": nota(linha),
        "botao_principal": principal,
        "botao_flutuante": flutuante,
        "rede": rede,
    }
    return re.sub(r"\{\{(\w+)\}\}", lambda m: campos[m.group(1)], modelo)


def celula(valor):
    return "'" + valor if valor.startswith(("=", "+", "-", "@")) else valor


def main():
    argumentos = argparse.ArgumentParser(description="Gera demos de barbearia a partir de uma lista.")
    argumentos.add_argument("lista")
    argumentos.add_argument("--base", default="[link]", help="endereco onde a pasta saida sera publicada")
    a = argumentos.parse_args()

    modelo = (PASTA / "modelo.html").read_text(encoding="utf-8")
    with open(a.lista, newline="", encoding="utf-8-sig") as arquivo:
        linhas = list(csv.DictReader(arquivo))

    SAIDA.mkdir(exist_ok=True)
    vistos, usados, contatos = set(), set(), []
    for linha in linhas:
        nome, telefone = linha.get("title", "").strip(), linha.get("phone", "").strip()
        chave = re.sub(r"\D", "", telefone) or slug(nome)
        site = linha.get("website", "").strip()
        if not nome or chave in vistos or not sem_site(site):
            continue
        vistos.add(chave)
        if not celular(telefone):
            continue
        base_slug, pasta, n = slug(nome), slug(nome), 2
        while pasta in usados:
            pasta, n = f"{base_slug}-{n}", n + 1
        usados.add(pasta)
        (SAIDA / pasta).mkdir(exist_ok=True)
        (SAIDA / pasta / "index.html").write_text(pagina(modelo, linha), encoding="utf-8")
        link = a.base if a.base == "[link]" else f"{a.base.rstrip('/')}/{pasta}/"
        motivo = ("vi que o link de vocês leva para outra plataforma, não para um site próprio"
                  if site else "não encontrei um site de vocês")
        contatos.append({"barbearia": celula(nome), "whatsapp": celular(telefone), "demo": pasta,
                         "mensagem": MENSAGEM.format(nome=nome, motivo=motivo, link=link),
                         "status": ""})

    contatos.sort(key=lambda c: "outra plataforma" in c["mensagem"])
    (SAIDA / "index.html").write_text(
        '<!doctype html><meta charset="utf-8"><meta name="robots" content="noindex"><title>Demonstrações</title>',
        encoding="utf-8")
    (SAIDA / "_headers").write_text("/*\n  X-Robots-Tag: noindex, nofollow\n", encoding="utf-8")
    anteriores = PASTA / "contatos.csv"
    if anteriores.exists():
        with open(anteriores, newline="", encoding="utf-8-sig") as arquivo:
            separador = ";" if arquivo.readline().count(";") > 2 else ","
            arquivo.seek(0)
            status = {c.get("whatsapp"): c.get("status") for c in csv.DictReader(arquivo, delimiter=separador)}
        for contato in contatos:
            contato["status"] = status.get(contato["whatsapp"]) or ""
    campos = ["barbearia", "whatsapp", "demo", "mensagem", "status"]
    with open(PASTA / "contatos.csv", "w", newline="", encoding="utf-8-sig") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=campos)
        escritor.writeheader()
        escritor.writerows(contatos)
    print(f"{len(linhas)} linhas na lista, {len(contatos)} demos geradas (sem site próprio e com celular).")
    for contato in contatos:
        print(f"  {contato['demo']}")


if __name__ == "__main__":
    main()
