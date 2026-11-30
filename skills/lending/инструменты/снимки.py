# Источник: навык lending (NeuroAkyl, 30.11.2026). Mac, Windows, Linux; Python 3.8+, без библиотек; нужен Chrome или Edge.
"""Проверка лендинга: снимки телефона (390 px), «Версии для ПК» и компьютера плюс проверка самой страницы.

  python3 -I снимки.py <папка сайта> [папка для снимков] [--stranica index-kg.html]
  python3 -I снимки.py http://127.0.0.1:4180/?lang=kg снимки        (готовая сборка по адресу: только снимки)
  Windows: py -I вместо python3 -I.  Свой путь к браузеру — переменная CHROME.

Сервер поднимает сам. ✗ — выкладывать нельзя, ! — посмотри и реши. Код выхода 1, если есть ✗.
Снимки потом открой и посмотри глазами: скрипт не видит, красиво ли и читается ли.
"""
import argparse
import functools
import html
import http.server
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.parse
from pathlib import Path

for potok in (sys.stdout, sys.stderr):
    try:
        potok.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

VYSOTA = 1400       # высота одного снимка телефона
MAKS_SNIMKOV = 12

# Рамка ровно 390 px: headless Chrome сам уже ~500 px не сужается.
RAMKA = """<!doctype html><meta charset="utf-8">
<body style="margin:0;background:#333;overflow:hidden">
<div id="box" style="height:1400px;width:390px;overflow:hidden;position:relative">
<iframe id="f" style="border:0;width:390px;position:absolute;left:0"></iframe></div>
<pre id="zamer" style="display:none"></pre>
<script>
const p = new URLSearchParams(location.search), f = document.getElementById('f')
const zamer = p.has('zamer')
f.style.height = (zamer ? 844 : Math.max(+p.get('h') || 14000, 1400)) + 'px'
f.style.top = -(+p.get('y') || 0) + 'px'
// В рамке блоки ниже первого экрана «не видны» браузеру и остались бы прозрачными: показываем всё и грузим картинки сразу.
const pokazat = () => { try {
  const d = f.contentDocument
  d.documentElement.classList.add('fm')
  const s = d.createElement('style')
  s.textContent = '*{transition:none!important;animation:none!important}.rv{opacity:1!important;transform:none!important}'
  d.head.appendChild(s)
  d.querySelectorAll('img[loading]').forEach(i => i.loading = 'eager')
} catch (e) {} }   // чужой адрес — сюда нельзя, там работает ?fm
f.onload = () => { pokazat(); if (zamer) setTimeout(merit, 2500) }
const merit = () => {
  const d = f.contentDocument, w = f.contentWindow
  const prokrutka = el => { for (let e = el.parentElement; e && e !== d.body; e = e.parentElement)
    if (/(auto|scroll)/.test(w.getComputedStyle(e).overflowX)) return true; return false }
  const imya = el => el.tagName.toLowerCase() + ' «' + (el.textContent || el.getAttribute('src') || '').trim().replace(/\\s+/g, ' ').slice(0, 40) + '»'
  const shire = [], melko = []
  for (const el of d.body.querySelectorAll('*')) {
    const r = el.getBoundingClientRect()
    if (!r.width || !r.height) continue
    if (r.right > 391 && !prokrutka(el) && shire.length < 4) shire.push(imya(el))
    const svoi = [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim().length > 1)
    if (svoi && parseFloat(w.getComputedStyle(el).fontSize) < 14) melko.push(imya(el))
  }
  const bitye = [...d.images].filter(i => i.complete && !i.naturalWidth).map(i => i.getAttribute('src'))
  document.getElementById('zamer').textContent = JSON.stringify({
    vysota: d.documentElement.scrollHeight, shirina: d.documentElement.scrollWidth,
    shire, melko: melko.slice(0, 4), melkoVsego: melko.length, bitye })
}
f.src = p.get('src')
</script>"""

itog = []


def ok(t): itog.append(("✓", t))
def bad(t): itog.append(("✗", t))
def tip(t): itog.append(("!", t))


def brauzer():
    kandidaty = [os.environ.get("CHROME")]
    if sys.platform == "darwin":
        for koren in (Path("/Applications"), Path.home() / "Applications"):
            for app in ("Google Chrome", "Microsoft Edge", "Chromium", "Brave Browser"):
                kandidaty.append(str(koren / f"{app}.app" / "Contents" / "MacOS" / app))
    elif os.name == "nt":
        for per in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
            koren = os.environ.get(per)
            if koren:
                kandidaty.append(os.path.join(koren, "Google", "Chrome", "Application", "chrome.exe"))
                kandidaty.append(os.path.join(koren, "Microsoft", "Edge", "Application", "msedge.exe"))
    for k in kandidaty:
        if k and Path(k).is_file():
            return k
    for k in ("google-chrome", "chromium", "chromium-browser", "microsoft-edge", "chrome", "msedge"):
        if shutil.which(k):
            return shutil.which(k)
    sys.exit("✗ не найден Chrome или Edge. Поставь Google Chrome (google.com/chrome) или укажи путь в переменной CHROME.")


class Tihii(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        if urllib.parse.urlsplit(self.path).path == "/__ramka.html":
            telo = RAMKA.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(telo)))
            self.end_headers()
            self.wfile.write(telo)
            return
        super().do_GET()


def server(papka):
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Tihii, directory=str(papka)))
    s.daemon_threads = True
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{s.server_address[1]}"


def chrome(put, profil, *args):
    cmd = [put, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--no-default-browser-check",
           f"--user-data-dir={profil}", "--virtual-time-budget=15000", *args]
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=90)
        return r.stdout.decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        return ""


def snimok(put, profil, kuda, razmer, adres):
    if kuda.exists():
        kuda.unlink()
    chrome(put, profil, f"--window-size={razmer}", f"--screenshot={kuda}", adres)
    if not kuda.exists() or kuda.stat().st_size < 1000:
        bad(f"снимок «{kuda.name}» не получился — запусти ещё раз")


def vidimoe(tekst):
    for shablon in (r"<!--.*?-->", r"<script\b.*?</script>", r"<style\b.*?</style>"):
        tekst = re.sub(shablon, " ", tekst, flags=re.S | re.I)
    return tekst


def proverit_kod(sait, stranica):
    """Проверки по файлам: то, на чём реально ловились, — заглушки, чужой номер, битые пути, личное в папке выкладки."""
    t = (sait / stranica).read_text(encoding="utf-8", errors="replace")
    vid = vidimoe(t)

    if re.search(r"<meta[^>]+name=[\"']viewport[\"']", t, re.I):
        ok("meta viewport на месте")
    else:
        bad("нет <meta name=\"viewport\"> — на телефоне будет мелко")
    if "screen.width" in t and "zoom" in t:
        ok("защита от «Версии для ПК» на месте")
    else:
        bad("нет защиты от «Версии для ПК» (SKILL.md, раздел 4)")

    zaglushki = re.findall(r"\[[^\[\]<>\n]*[A-Za-zА-Яа-яЁё0-9.…][^\[\]<>\n]*\]", vid)
    zaglushki += [m for m in re.findall(r"[\"'](\[[^\"'\n]*\])[\"']", " ".join(re.findall(r"<script\b.*?</script>", t, re.S | re.I)))
                  if re.search(r"[А-Яа-яЁё…]", m)]
    if zaglushki:
        bad(f"не заменены заглушки в [скобках]: {len(zaglushki)}, например {', '.join(dict.fromkeys(zaglushki[:3]))}")
    else:
        ok("заглушек в [скобках] не осталось")
    if re.search(r"996000000000|\b(wa\.me/)?0{9,}\b", t):
        bad("в кнопке стоит номер-заглушка — впиши настоящий номер WhatsApp")
    elif not re.search(r"wa\.me/|t\.me/|api\.whatsapp\.com|tel:|<form\b", t):
        tip("на странице нет ссылки на WhatsApp, Telegram, звонок или формы — куда человек напишет?")

    net = []
    ssylki = re.findall(r"(?:src|href|poster)=[\"']([^\"']+)[\"']", vid, re.I)
    ssylki += re.findall(r"<meta[^>]+property=[\"']og:image[\"'][^>]+content=[\"']([^\"']+)[\"']", vid, re.I)
    for s in ssylki:
        s = html.unescape(s)
        if re.match(r"^(https?:|//|#|mailto:|tel:|data:|\[)", s) or not s.strip():
            continue
        put = urllib.parse.unquote(s.split("#")[0].split("?")[0])
        if not put:
            continue
        f = (sait / stranica).parent / put.lstrip("/") if not put.startswith("/") else sait / put.lstrip("/")
        if not f.exists() and put not in net:
            net.append(put)
    if net:
        bad(f"нет файлов, на которые ссылается страница: {', '.join(net[:6])}")
    else:
        ok("все картинки и файлы на месте")
    og = re.search(r"<meta[^>]+property=[\"']og:image[\"'][^>]+content=[\"']([^\"']+)[\"']", vid, re.I)
    if og and not og.group(1).startswith("http"):
        tip("превью ссылки (og:image): после выкладки замени на полный адрес https://…/img/og.jpg, иначе WhatsApp его не покажет")

    lishnee = [p.relative_to(sait).as_posix() for p in sait.rglob("*")
               if p.is_file() and (p.suffix.lower() in (".md", ".env", ".docx", ".xlsx") or p.name.startswith(".env"))]
    if lishnee:
        bad(f"в папке сайта лежат рабочие файлы, после выкладки их увидят все: {', '.join(lishnee[:5])}. Вынеси из папки сайта")
    else:
        ok("в папке сайта нет рабочих файлов и ключей")

    css = " ".join(re.findall(r"<style\b.*?</style>", t, re.S | re.I)) + " ".join(
        p.read_text(encoding="utf-8", errors="ignore") for p in sait.rglob("*.css"))
    css = re.sub(r"/\*.*?\*/", " ", css, flags=re.S)
    if re.search(r"[\d.]+[sld]?v[wh]\b", css):
        tip("размеры в vw/vh: в «Версии для ПК» раздуваются, на снимках искажаются — замени на cqi")
    tyazheloe = [x for x in ("backdrop-filter", "scroll-snap") if x in css]
    if tyazheloe:
        tip(f"в стилях {', '.join(tyazheloe)} — на телефоне тормозит, убери")
    heic = [p.name for p in sait.rglob("*") if p.suffix.lower() in (".heic", ".heif")]
    if heic:
        bad(f"фото в формате HEIC не откроются на Android и в части браузеров, переведи в jpg: {', '.join(heic[:4])}")
    bolshie = [p.name for p in sait.rglob("*") if p.is_file() and p.stat().st_size > 1_500_000]
    if bolshie:
        tip(f"тяжёлые файлы (больше 1,5 МБ), на телефоне будут грузиться долго: {', '.join(bolshie[:4])}")


def main():
    ap = argparse.ArgumentParser(description="Проверка лендинга: снимки и разбор страницы")
    ap.add_argument("chto", help="папка сайта (где index.html) или адрес http://…")
    ap.add_argument("kuda", nargs="?", default="снимки", help="папка для снимков (не внутри папки сайта)")
    ap.add_argument("--stranica", default="index.html")
    a = ap.parse_args()

    kuda = Path(a.kuda).expanduser().resolve()
    po_adresu = a.chto.startswith(("http://", "https://"))
    sait = None
    if not po_adresu:
        sait = Path(a.chto).expanduser().resolve()
        if not (sait / a.stranica).is_file():
            sys.exit(f"✗ нет файла {sait / a.stranica}")
        if kuda == sait or sait in kuda.parents:
            sys.exit("✗ снимки не кладут внутрь папки сайта — они уйдут в интернет. Укажи папку рядом.")
        proverit_kod(sait, a.stranica)
    kuda.mkdir(parents=True, exist_ok=True)
    for staryi in kuda.glob("телефон-*.png"):
        staryi.unlink()

    put = brauzer()
    profil = tempfile.mkdtemp(prefix="lending-chrome-")
    pustaya = tempfile.mkdtemp(prefix="lending-ramka-")
    try:
        koren = server(sait if sait else pustaya)
        adres = a.chto if po_adresu else f"{koren}/{urllib.parse.quote(a.stranica)}"
        v_ramke = adres + (("&" if "?" in adres else "?") + "fm=1.001" if po_adresu else "")
        ramka = f"{koren}/__ramka.html?src={urllib.parse.quote(v_ramke, safe='')}"
        vysota = 7000
        if sait:
            dom = chrome(put, profil, "--window-size=800,900", "--dump-dom", ramka + "&zamer=1")
            m = re.search(r"<pre id=\"zamer\"[^>]*>(\{.*?\})</pre>", dom, re.S)
            if not m:
                tip("не удалось измерить страницу — проверь горизонтальную прокрутку и мелкий текст по снимкам")
            else:
                z = json.loads(html.unescape(m.group(1)))
                vysota = z["vysota"]
                if z["shirina"] > 391 or z["shire"]:
                    bad(f"на телефоне что-то шире экрана ({z['shirina']} px из 390): {'; '.join(z['shire']) or 'ищи по снимкам'}")
                else:
                    ok("на телефоне ничего не вылезает вбок")
                if z["melkoVsego"]:
                    tip(f"текст мельче 14 px: {z['melkoVsego']} мест, например {'; '.join(z['melko'])}")
                else:
                    ok("мелкого текста нет")
                if z["bitye"]:
                    bad(f"картинки не открываются: {', '.join(map(str, z['bitye'][:5]))}")
        shtuk = min(MAKS_SNIMKOV, max(1, math.ceil(vysota / VYSOTA)))
        for i in range(shtuk):
            snimok(put, profil, kuda / f"телефон-{i + 1:02d}.png", f"800,{VYSOTA}",
                   f"{ramka}&y={i * VYSOTA}&h={vysota}")
        razdelitel = "&" if "?" in adres else "?"
        snimok(put, profil, kuda / "версия-для-пк.png", "980,2400", f"{adres}{razdelitel}fm=2.51")
        # fm=1.001 — масштаб тот же, но блоки сразу видны: иначе кадр ловит их посреди появления
        snimok(put, profil, kuda / "компьютер.png", "1280,1400", f"{adres}{razdelitel}fm=1.001")
        if vysota > MAKS_SNIMKOV * VYSOTA:
            tip(f"страница очень длинная ({vysota} px) — снята не вся; сокращай")
    finally:
        shutil.rmtree(profil, ignore_errors=True)
        shutil.rmtree(pustaya, ignore_errors=True)

    for z, t in itog:
        print(f"{z} {t}")
    print(f"\nснимки ({shtuk} телефона, «Версия для ПК», компьютер): {kuda}")
    plohih = sum(1 for z, _ in itog if z == "✗")
    if po_adresu and not plohih:
        print("СНИМКИ ГОТОВЫ. По адресу сама страница не разбирается: для проверки запусти ещё раз с папкой сайта.")
    else:
        print("ПРОВЕРКА ПРОЙДЕНА — теперь открой снимки и посмотри глазами" if not plohih else f"ЧИНИТЬ: {plohih}")
    return 1 if plohih else 0


if __name__ == "__main__":
    sys.exit(main())
