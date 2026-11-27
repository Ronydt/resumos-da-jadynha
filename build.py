# -*- coding: utf-8 -*-
"""Gera o site estático "divando com Jadynha".

Lê:
  data/manifesto.json   ordem das aulas/tópicos e caminhos das imagens (fonte da verdade)
  data/conteudo.json    textos dos resumos, macetes e questões
  data/capitulos.json   (opcional) {"<slug>": [{"id": "t01", "start": 0, "dur": 68.7}, ...]}
  templates/*.tpl.html  esqueleto das páginas (mesma marcação de index.html / aula-exemplo.html)

Escreve:
  index.html e <slug>.html para cada aula do manifesto.

Uso:  python site/build.py   (de qualquer pasta)
"""
import html
import json
import math
import os
import re
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
SITE_TITLE = "Fisiologia Humana e Biofísica"
SITE_SUBTITLE = "Revisão para a prova"


def load(rel, default=None):
    p = os.path.join(ROOT, rel)
    if not os.path.exists(p):
        return default
    with open(p, encoding="utf-8") as f:
        return f.read() if rel.endswith(".html") else json.load(f)


def esc(s):
    return html.escape(str(s), quote=False)


def attr(s):
    return html.escape(str(s), quote=True)


def rich(s, strong_cls="font-semibold text-neutral-900"):
    """Escapa o texto e converte **negrito** em <strong>."""
    return re.sub(r"\*\*(.+?)\*\*", r'<strong class="%s">\1</strong>' % strong_cls, esc(s))


def fill(tpl, **kw):
    for k, v in kw.items():
        tpl = tpl.replace("{{%s}}" % k, str(v))
    return tpl


def mmss(sec):
    sec = int(round(sec))
    return "%02d:%02d" % (sec // 60, sec % 60)


def plural(n, one, many):
    return "%d %s" % (n, one if n == 1 else many)


def fmt_num(x):
    x = round(float(x), 1)
    return str(int(x)) if x == int(x) else str(x)


# ---------------------------------------------------------------- fragmentos
CARD = """        <!-- CARD:START -->
        <a href="{{href}}" data-slug="{{slug}}" data-card data-search="{{search_text}}" class="card anim-up group flex flex-col rounded-2xl border border-neutral-200 bg-white p-3 transition hover:border-neutral-400">
          <div class="card-thumb flex aspect-square items-center justify-center rounded-xl text-5xl" style="background-color:{{color}}">{{icon}}</div>
          <div class="flex flex-1 flex-col px-1 pb-1 pt-4">
            <h3 class="text-[15px] font-semibold leading-snug text-neutral-900">{{title}}</h3>
            <p class="mt-1.5 text-xs leading-relaxed text-neutral-500">{{description}}</p>
            <p class="mt-auto pt-4 text-[11px] font-medium text-neutral-400">▶ {{meta}}</p>
          </div>
        </a>
        <!-- CARD:END -->"""

VIDEO = """            <div class="skel skel-dark mx-auto aspect-[9/16] w-full max-w-[45vh] overflow-hidden rounded-2xl">
              <video id="player" class="h-full w-full object-contain" controls preload="none" playsinline
                poster="{{poster_src}}" src="{{video_src}}"></video>
            </div>"""

VIDEO_PLACEHOLDER = """            <div class="mx-auto flex aspect-[9/16] w-full max-w-[45vh] items-center justify-center overflow-hidden rounded-2xl bg-neutral-200">
              <span class="text-sm font-medium text-neutral-500">Vídeo em produção</span>
            </div>"""

CHAPTER_SEG = """              <!-- CHAPTER_SEG:START -->
              <button type="button" class="chapter-seg h-full rounded-full" style="flex: {{duration_s}}" data-start="{{start_s}}" title="{{chapter_title}}" aria-label="Ir para {{chapter_title}}"></button>
              <!-- CHAPTER_SEG:END -->"""

CHAPTER = """              <!-- CHAPTER:START -->
              <li><button type="button" class="chapter-item flex w-full items-center gap-4 rounded-lg px-2 py-2 text-left hover:bg-neutral-50" data-start="{{start_s}}">
                <span class="{{time_cls}}w-12 shrink-0 font-mono text-xs text-blue-600">{{start_mmss}}</span>
                <span class="chapter-title text-neutral-700">{{chapter_title}}</span>
              </button></li>
              <!-- CHAPTER:END -->"""

QUESTION_GROUP = """              <!-- QGROUP:START -->
              <div class="space-y-4">
                <div class="text-[11px] font-medium uppercase tracking-wider text-neutral-500">{{topic_label}} · <span class="normal-case tracking-normal">{{topic_title}}</span></div>
{{questions}}
              </div>
              <!-- QGROUP:END -->"""

QUESTION = """                <!-- QUESTION:START -->
                <div class="question anim-up rounded-2xl border border-neutral-200 p-4" data-question="{{q_id}}">
                  <div class="mb-3 flex items-center justify-between">
                    <span class="text-[11px] font-medium uppercase tracking-wider text-neutral-400">Questão {{q_number}}</span>
                    <span class="q-status-ok items-center text-[11px] font-medium text-green-600">✓ Acertou</span>
                    <span class="q-status-bad items-center text-[11px] font-medium text-red-600">✕ Errou</span>
                  </div>
                  <p class="text-sm font-medium leading-relaxed">{{q_text}}</p>
                  <div class="mt-3 space-y-2">
{{options}}
                  </div>
                  <p class="why mt-3 rounded-xl bg-neutral-50 px-3 py-2.5 text-xs leading-relaxed text-neutral-600"><span class="font-semibold text-neutral-800">Por quê:</span> {{q_explanation}}</p>
                </div>
                <!-- QUESTION:END -->"""

OPTION = """                    <!-- OPTION:START -->
                    <label class="opt flex cursor-pointer items-start gap-3 rounded-xl border border-neutral-200 px-3 py-2.5 text-sm">
                      <input type="radio" name="{{q_id}}" class="sr-only"><span class="opt-mark mt-1 h-3 w-3 shrink-0 rounded-full border border-neutral-300"></span>
                      <span>{{opt_text}}</span>
                    </label>
                    <!-- OPTION:END -->"""

OPTION_CORRECT = """                    <!-- OPTION:START -->
                    <label class="opt opt-correct flex cursor-pointer items-start gap-3 rounded-xl border border-neutral-200 px-3 py-2.5 text-sm" data-correct="true">
                      <input type="radio" name="{{q_id}}" class="sr-only"><span class="opt-mark mt-1 h-3 w-3 shrink-0 rounded-full border border-neutral-300"></span>
                      <span>{{opt_text}}</span>
                    </label>
                    <!-- OPTION:END -->"""

TOPIC = """          <!-- TOPIC:START -->
          <article class="reveal rounded-xl bg-white">
            <header class="px-4 py-4 sm:px-5">
              <div>
                <div class="text-[11px] font-medium uppercase tracking-wider text-neutral-400">{{topic_label}}</div>
                <h3 class="mt-0.5 text-base font-medium">{{topic_title}}</h3>
              </div>
            </header>
            <div class="space-y-6 border-t border-neutral-100 px-4 pb-6 pt-5 sm:px-5">
{{blocks}}
{{tips_box}}
            </div>
          </article>
          <!-- TOPIC:END -->"""

BLOCK = """              <!-- BLOCK:START -->
              <div class="flex flex-col gap-4 sm:flex-row sm:items-start sm:gap-6">
                <div class="img-fallback skel aspect-video w-full shrink-0 overflow-hidden rounded-2xl sm:aspect-[5/4] sm:w-[280px] lg:w-[340px]">
                  <img src="{{img_src}}" alt="{{img_alt}}" loading="lazy" class="h-full w-full object-cover" decoding="async" onerror="this.style.display='none';this.parentNode.classList.remove('skel')">
                </div>
                <p class="max-w-prose text-sm leading-relaxed text-neutral-600">{{paragraph_html}}</p>
              </div>
              <!-- BLOCK:END -->"""

TIPS_BOX = """
              <div class="rounded-xl border border-amber-200 bg-amber-50/60 p-4">
                <div class="mb-2 text-[11px] font-medium uppercase tracking-wider text-amber-700">Macetes</div>
                <ul class="space-y-1.5 text-sm text-neutral-700">
{{tips}}
                </ul>
              </div>"""

TIP = """                  <!-- TIP:START -->
                  <li class="flex gap-2"><span class="text-amber-500">•</span><span>{{tip_html}}</span></li>
                  <!-- TIP:END -->"""


# ---------------------------------------------------------------- construção
def chapters_for(slug, topics, caps):
    """Lista (start, dur) por tópico. None quando não há durações para esta aula."""
    rows = (caps or {}).get(slug)
    if not rows:
        return None
    by_id = {r["id"]: r for r in rows}
    out = []
    for t in topics:
        r = by_id.get(t["id"])
        if r is None:
            print("  aviso: capitulos.json sem o tópico %s em %s; usando largura igual" % (t["id"], slug))
            return None
        out.append((float(r.get("start", 0)), float(r.get("dur", 0)) or 1.0))
    return out


def build_lesson(ma, ca, caps, tpl):
    slug = ma["slug"]
    topics = ma["topics"]
    ctopics = {t["id"]: t for t in ca["topics"]}

    # vídeo: verificação no momento do build
    video_rel = "videos/%s.mp4" % slug
    has_video = os.path.exists(os.path.join(ROOT, video_rel))
    video_html = fill(VIDEO, video_src=video_rel, poster_src="img/poster-%s.jpg" % slug) if has_video else VIDEO_PLACEHOLDER

    # capítulos
    chaps = chapters_for(slug, topics, caps)
    segs, items = [], []
    for i, t in enumerate(topics):
        if chaps:
            start, dur = chaps[i]
            segs.append(fill(CHAPTER_SEG, duration_s=fmt_num(dur), start_s=fmt_num(start), chapter_title=attr(t["title"])))
            items.append(fill(CHAPTER, start_s=fmt_num(start), time_cls="", start_mmss=mmss(start), chapter_title=esc(t["title"])))
        else:
            segs.append(fill(CHAPTER_SEG, duration_s="1", start_s="0", chapter_title=attr(t["title"])))
            items.append(fill(CHAPTER, start_s="0", time_cls="hidden ", start_mmss="00:00", chapter_title=esc(t["title"])))

    # questões (agrupadas por tópico) e resumo
    groups, topic_html = [], []
    qn = 0
    for i, t in enumerate(topics):
        ct = ctopics[t["id"]]
        label = "Tópico %02d" % (i + 1)
        qs = []
        for q in ct["questions"]:
            qn += 1
            qid = "q%d" % qn
            opts = "\n".join(
                fill(OPTION_CORRECT if k == q["a"] else OPTION, q_id=qid, opt_text=esc(o))
                for k, o in enumerate(q["opts"]))
            qs.append(fill(QUESTION, q_id=qid, q_number=qn, q_text=esc(q["q"]), options=opts,
                           q_explanation=esc(q["why"])))
        groups.append(fill(QUESTION_GROUP, topic_label=label, topic_title=esc(t["title"]), questions="\n".join(qs)))

        cblocks = ct.get("blocks", [])
        blocks = []
        for k, im in enumerate(t["images"]):
            texto = cblocks[k]["texto"] if k < len(cblocks) else im["conteudo"]
            para = '<strong class="font-semibold text-neutral-900">%s.</strong> %s' % (esc(im["title"]), rich(texto))
            blocks.append(fill(BLOCK, img_src=attr(im["img"]), img_alt=attr(im["title"]), paragraph_html=para))
        tips = ct.get("tips", [])
        tips_box = fill(TIPS_BOX, tips="\n".join(fill(TIP, tip_html=rich(x, "font-semibold")) for x in tips)) if tips else ""
        topic_html.append(fill(TOPIC, topic_label=label, topic_title=esc(t["title"]),
                               blocks="\n".join(blocks), tips_box=tips_box))

    n_top = len(topics)
    if has_video and chaps:
        total = max(s + d for s, d in chaps)
        vid_meta = "%d min" % max(1, math.ceil(total / 60))
    elif has_video:
        vid_meta = None
    else:
        vid_meta = "vídeo em breve"
    kicker_parts = [ca["kicker"], plural(n_top, "tópico", "tópicos")] + ([vid_meta] if vid_meta else [])

    page = fill(tpl,
                page_title=attr("%s · divando com Jadynha" % ma["title"]),
                lesson_short=esc(ca["short"]),
                video_html=video_html,
                chapter_segs="\n".join(segs),
                chapter_items="\n".join(items),
                lesson_kicker=esc(" · ".join(kicker_parts)),
                lesson_title=esc(ca["title"]),
                lesson_description=esc(ca["description"]),
                question_count=qn,
                question_groups="\n".join(groups),
                topics_html="\n".join(topic_html))
    with open(os.path.join(ROOT, "%s.html" % slug), "w", encoding="utf-8", newline="\n") as f:
        f.write(page)

    card_meta = " · ".join([plural(n_top, "tópico", "tópicos")] + ([vid_meta] if vid_meta else []) +
                           [plural(qn, "questão", "questões")])
    card = fill(CARD,
                href="%s.html" % slug, slug=slug,
                search_text=attr(" ".join([ma["title"]] + [t["title"] for t in topics])),
                color=ca["color"], icon=ca["icon"], title=esc(ma["title"]),
                description=esc("; ".join(t["title"] for t in topics)),
                meta=card_meta)
    if not has_video and os.path.exists(os.path.join(ROOT, "..", "videos", "%s.mp4" % slug)):
        print("  nota: %s.mp4 existe em ../videos, mas a página procura em site/videos/" % slug)
    return card, qn, has_video, bool(chaps)


def main():
    mani = load("data/manifesto.json")
    cont = load("data/conteudo.json")
    caps = load("data/capitulos.json")
    tpl_index = load("templates/index.tpl.html")
    tpl_aula = load("templates/aula.tpl.html")
    if not all([mani, cont, tpl_index, tpl_aula]):
        sys.exit("faltam arquivos de entrada (manifesto, conteudo ou templates)")
    caulas = {a["slug"]: a for a in cont["aulas"]}

    cards = []
    for ma in mani["aulas"]:
        if ma["slug"] not in caulas:
            sys.exit("conteudo.json não tem a aula %s" % ma["slug"])
        card, qn, has_video, has_caps = build_lesson(ma, caulas[ma["slug"]], caps, tpl_aula)
        cards.append(card)
        print("%-8s %2d questões  vídeo: %-3s capítulos: %s" % (
            ma["slug"], qn, "sim" if has_video else "não", "sim" if has_caps else "não"))

    index = fill(tpl_index, site_title=esc(SITE_TITLE), site_subtitle=esc(SITE_SUBTITLE),
                 lesson_count=len(cards), cards="\n".join(cards))
    with open(os.path.join(ROOT, "index.html"), "w", encoding="utf-8", newline="\n") as f:
        f.write(index)
    print("index.html: %d cards" % len(cards))


if __name__ == "__main__":
    main()


# Recompila o CSS do Tailwind (classes usadas nas páginas) — sem CDN em produção
if __name__ == '__main__':
    import subprocess as _sp, os as _os
    _tw = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '.tw')
    if _os.path.isdir(_tw):
        _sp.run('npx tailwindcss -i in.css -o ../tw.css --minify', cwd=_tw, shell=True, check=False, capture_output=True)
        print('tw.css recompilado')
