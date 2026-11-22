"""Автообновление пакета «Умный Claude».

Без аргументов — режим хука SessionStart: раз в 6 часов при открытии нового чата тихо проверяет GitHub.
Есть новая версия — скачивает, ставит (install.py --tiho) и передаёт Claude, что нового, чтобы он сказал человеку одной строкой.
Нет интернета, слабая сеть, ошибка — молчит и пробует в следующий раз. Чат из-за обновления не ждёт дольше ~20 секунд.
  --seichas   обновить прямо сейчас, с выводом для человека (навык obnovit)
  --proverka  только сказать, есть ли обновление, ничего не менять (proverka.py)
Выключить: строка UMNYI_BEZ_OBNOVLENIY=1 в ~/.claude/.env.
Личные файлы человека не трогает: в папке пакета только код пакета, всё личное лежит в других местах.
Заодно обновляет навыки завода, монтажа и парсера (~/.claude/skills/…): их данные лежат в Projects, не в навыке.
Правки прямо в файлах навыка сохраняются патчем в Projects/завод/_правки-навыков/ и навык встаёт на версию с GitHub;
новые пакеты монтажа (package.json, requirements) доставляет его install.py.
"""
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CLAUDE = Path.home() / ".claude"
SOST = CLAUDE / "umnyi-sostoyanie.json"
RAZ_V = 6 * 3600
SETEVOI_TAIMAUT = 20
NAVYKI = ("zavod", "montazh", "instagram-parser")  # ставятся заводом из GitHub; без этого правки до ученика не доходят
SKAZANO = []

seichas = "--seichas" in sys.argv
tolko_proverka = "--proverka" in sys.argv
hook = not (seichas or tolko_proverka)


def git(*args, timeout=10):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", LC_ALL="C")
    r = subprocess.run(["git", "-C", str(ROOT)] + list(args), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout, env=env)
    return r.returncode, (r.stdout or "").strip(), (r.stderr or "").strip()


def sost_read():
    try:
        return json.loads(SOST.read_text(encoding="utf-8"))
    except Exception:
        return {}


def sost_write(s):
    try:
        SOST.write_text(json.dumps(s, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except Exception:
        pass


def vyklyucheno():
    try:
        tekst = (CLAUDE / ".env").read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return False
    return re.search(r"^[ \t]*UMNYI_BEZ_OBNOVLENIY[ \t]*=[ \t]*1[ \t]*$", tekst, re.M) is not None


def versiya():
    try:
        return (ROOT / "VERSIYA").read_text(encoding="utf-8").strip()
    except Exception:
        return "?"


def chto_novogo(staraya):
    """Разделы ЧТО-НОВОГО.md новее старой версии («## 1.0.1 — дата»)."""
    try:
        tekst = (ROOT / "ЧТО-НОВОГО.md").read_text(encoding="utf-8")
    except Exception:
        return ""
    kuski = re.split(r"^## ", tekst, flags=re.M)[1:]
    nado = []
    for k in kuski:
        if k.split()[0] == staraya:
            break
        nado.append("## " + k.strip())
    return "\n".join(nado)[:1500]


def skazat(tekst):
    """Хук: передать Claude. Иначе: напечатать человеку."""
    if hook:
        SKAZANO.append(tekst)  # хук печатает один JSON в конце: два подряд Claude Code не разберёт
    else:
        print(tekst)


def papka_proektov():
    try:
        p = json.loads(SOST.read_text(encoding="utf-8")).get("proekty")
        if p:
            return Path(p)
    except Exception:
        pass
    return Path.home() / "Projects"


PAKETY = ("package.json", "package-lock.json", "requirements.txt", "requirements-light.txt", "install.py")


def obnovit_navyki():
    """Навыки из NAVYKI — до версии с GitHub. Возвращает [(имя, нужна_доустановка)].
    Правки человека в файлах навыка (не должно быть, но бывает: Claude подправил шаблон) не теряются:
    сохраняются патчем в Projects/завод/_правки-навыков/, потом ставится версия с GitHub. Ошибка одного навыка не мешает остальным."""
    est = []
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", LC_ALL="C")
    for imya in NAVYKI:
        d = CLAUDE / "skills" / imya
        if not (d / ".git").exists():
            continue
        try:
            g = lambda *a: subprocess.run(["git", "-C", str(d)] + list(a), capture_output=True, text=True,
                                          encoding="utf-8", errors="replace", timeout=SETEVOI_TAIMAUT, env=env)
            do = g("rev-parse", "HEAD").stdout.strip()
            r = g("pull", "--ff-only", "--quiet")
            if r.returncode != 0:  # правки в файлах навыка или разошлась история — сохранить и взять GitHub
                if g("fetch", "--quiet", "origin").returncode != 0:
                    if not hook:
                        print(f"! {imya}: нет связи с GitHub, обновлю позже")
                    continue
                verh = g("rev-parse", "@{u}").stdout.strip() or g("rev-parse", "origin/main").stdout.strip()
                if not verh:
                    continue
                patch = g("diff", "HEAD").stdout
                svoi = g("log", "--oneline", f"{verh}..HEAD").stdout.strip()
                if patch.strip() or svoi:
                    kuda = papka_proektov() / "завод" / "_правки-навыков"
                    kuda.mkdir(parents=True, exist_ok=True)
                    f = kuda / f"{imya}-{time.strftime('%Y-%m-%d-%H%M')}.patch"
                    f.write_text((f"# свои коммиты:\n{svoi}\n\n" if svoi else "") + patch, encoding="utf-8")
                    skazat(f"В навыке {imya} были правки прямо в его файлах — сохранил их в {f}, поставил версию с GitHub. "
                           "Если там что-то нужное человеку (цвета, настройки), перенеси это в Projects/завод/local.md или мозг.")
                if g("reset", "--hard", "--quiet", verh).returncode != 0:
                    if not hook:
                        print(f"! {imya}: не обновился")
                    continue
            posle = g("rev-parse", "HEAD").stdout.strip()
            if posle and posle != do:
                izm = g("diff", "--name-only", do, posle).stdout.split()
                est.append((imya, any(Path(x).name in PAKETY for x in izm)))
        except Exception:
            continue
    return est


def doustanovit(imya):
    """Новые пакеты навыка (монтаж: Node, Python) — повторный install.py навыка, он докачивает и ничего личного не трёт."""
    d = CLAUDE / "skills" / imya
    if not (d / "install.py").exists() or imya == "zavod":
        return
    print(f"… {imya}: новые пакеты, доставляю (несколько минут)", flush=True)
    r = subprocess.run([sys.executable, "-X", "utf8", "install.py", "--bez-paka"], cwd=d)  # пак звуков для node_modules не нужен: 5–30 мин сети
    print(f"✓ {imya}: пакеты на месте" if r.returncode == 0 else f"! {imya}: доустановка упала — запусти навык proverka")


def main():
    if hook:
        try:
            sys.stdin.read()  # Claude Code передаёт данные о чате — нам не нужны
        except Exception:
            pass
        if vyklyucheno():
            return 0
    s = sost_read()
    if hook and time.time() - s.get("posl_proverka", 0) < RAZ_V:
        return 0
    if not (ROOT / ".git").exists():
        if not hook:
            print("✗ папка пакета не из Git — обновляться неоткуда. Поставь пакет заново по README.")
        return 0

    try:
        kod, _, err = git("fetch", "--quiet", "origin", timeout=SETEVOI_TAIMAUT)
    except subprocess.TimeoutExpired:
        kod, err = 1, "долго нет ответа (слабый интернет?)"
    except FileNotFoundError:
        kod, err = 1, "не найден git"
    if kod != 0:
        s["posl_proverka"] = int(time.time()) - RAZ_V + 3600  # без сети не тормозим каждый чат: снова через час
        sost_write(s)
        if not hook:
            print(f"! обновление не проверено: {err[:200] or 'нет связи с GitHub'}. Попробуем позже.")
        return 0
    s["posl_proverka"] = int(time.time())
    sost_write(s)
    if not tolko_proverka:
        navyki = obnovit_navyki()
        if navyki:
            skazat("Обновились навыки: " + ", ".join(i for i, _ in navyki) + ". Новые правила и настройки работают со следующего чата; "
                   "человеку — одной строкой, только если он сейчас делает ролик.")
        zhdut = sorted(set(s.get("doustanovit", [])) | {i for i, nado in navyki if nado and i != "zavod"})
        if zhdut and hook:  # хук ждать минуты не может: запомнить и попросить Claude
            s["doustanovit"] = zhdut
            sost_write(s)
            skazat(f"У навыков {', '.join(zhdut)} новые пакеты: запусти в фоне `sh \"$HOME/.claude/umnyi/bin/py\" "
                   "\"$HOME/.claude/umnyi/obnovlenie.py\" --seichas`, человеку одной строкой «доставляю обновление монтажа».")
        elif zhdut:
            for imya in zhdut:
                doustanovit(imya)
            s.pop("doustanovit", None)
            sost_write(s)
        if not hook and not navyki:
            print("✓ завод, монтаж и парсер последней версии (или не стоят)")

    _, moya, _ = git("rev-parse", "HEAD")
    kod, ego, _ = git("rev-parse", "@{u}")
    if kod != 0:
        _, ego, _ = git("rev-parse", "origin/main")
    if not ego or moya == ego:
        if not hook:
            print(f"✓ Умный Claude последней версии ({versiya()})")
        return 0
    if tolko_proverka:
        print("! есть обновление пакета — скажи «обнови Умный Claude»")
        return 0

    staraya = versiya()
    kod, _, err = git("reset", "--hard", "--quiet", ego)  # в папке пакета нет личного: берём версию с GitHub целиком
    if kod != 0:
        skazat(f"Умный Claude: обновление не встало ({err[:200]}). Скажи человеку одной строкой и предложи «обнови Умный Claude».")
        return 0
    r = subprocess.run([sys.executable, "-I", "-X", "utf8", str(ROOT / "install.py"), "--tiho"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    novaya = versiya()
    if r.returncode != 0:
        skazat(f"Умный Claude обновился до {novaya}, но установка споткнулась:\n{(r.stdout + r.stderr)[-600:]}\n"
               "Почини сам по сообщению или запусти навык proverka. Человеку — одной строкой, что чинишь.")
        return 0
    novoe = chto_novogo(staraya) or "(список изменений пуст)"
    if hook:
        skazat(f"Пакет «Умный Claude» сам обновился: {staraya} → {novaya}. Скажи человеку одной строкой в начале ответа, "
               f"что нового, простыми словами. Новые правила полностью заработают со следующего чата.\n{novoe}")
    else:
        print(f"✓ Умный Claude обновлён: {staraya} → {novaya}\n{novoe}")
    return 0


def vyhod():
    if hook and SKAZANO:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "\n\n".join(SKAZANO)}},
                         ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # хук никогда не должен ломать открытие чата
        if not hook:
            print(f"✗ обновление: {e}")
    vyhod()
    sys.exit(0)
