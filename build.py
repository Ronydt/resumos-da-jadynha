# -*- coding: utf-8 -*-
"""Gera o site estático "divando com Jadynha".

Lê:
  data/manifesto.json   ordem das aulas/tópicos e caminhos das imagens (fonte da verdade)
  data/conteudo.json    textos dos resumos, macetes e questões
  data/capitulos.json   (opcional) {"<slug>": [{"id": "t01", "start": 0, "dur": 68.7}, ...]}
  data/fotos.json       (opcional) {"aNN": [{"src","legenda","credito","fonte"}]}  fotos reais (anatomia)
  data/identifique.json (opcional) {"aNN": {"img","title","itens":[...]}}       teste de identificação
  templates/*.tpl.html  esqueleto das páginas (mesma marcação de index.html / <slug>.html)

Escreve:
  index.html e <slug>.html para cada aula do manifesto.

Uso:  python site/build.py   (de qualquer pasta)

Seções: o manifesto tem "secoes" e cada aula tem "secao". Fisiologia,
fisiologia · prova final (fisiofinal), bioquímica e citologia usam templates/aula.tpl.html;
anatomia usa templates/anatomia.tpl.html.
Ordem na página inicial: SECTION_ORDER (fisiofinal primeiro: próxima prova).
Aulas de anatomia, fisiofinal, bioquímica ou citologia sem entrada em conteudo.json (ou com
tópicos faltando) viram página "em produção" (textos do manifesto), nunca quebram o build.
Seções tolerantes como bioquímica: TOLERANT (ícone/cor/kicker de reserva em FALLBACK).
Fisiologia (aula01–aula07, rins) continua exigindo conteudo.json completo.

Teste com dados alternativos:  DIVA_DATA=/pasta/com/jsons python build.py
(arquivos data/*.json presentes nessa pasta têm prioridade sobre site/data/).
"""
import html
import json
import math
import os
import re
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
SITE_TITLE = "Revisão para as provas"
SITE_SUBTITLE = "Fisiologia · Prova final · Citologia, Embriologia e Histologia · Bioquímica · Anatomia Humana · Fisiologia Humana e Biofísica"
SECTION_ORDER = ["fisiofinal", "citologia", "bioquimica", "anatomia", "fisiologia"]   # fisiofinal primeiro: próxima prova


def load(rel, default=None):
    p = os.path.join(ROOT, rel)
    alt = os.environ.get("DIVA_DATA")
    if alt and rel.startswith("data/") and os.path.exists(os.path.join(alt, rel[5:])):
        p = os.path.join(alt, rel[5:])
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


def build_lesson(ma, ca, caps, tpl, secao="fisiologia"):
    """Página no template de fisiologia. Em bioquímica, ca pode ser None ou incompleto
    (página/tópicos "em produção"); em fisiologia o comportamento é o original."""
    slug = ma["slug"]
    topics = ma["topics"]
    bioq = secao in TOLERANT
    em_producao = False
    if bioq:
        fb_map, fb_def, fb_kicker = TOLERANT[secao]
        fb_icon, fb_color = fb_map.get(slug, fb_def)
        num = re.sub(r"\D", "", slug)
        base = {"short": "Aula %s" % num if num else ma["title"], "kicker": fb_kicker,
                "title": ma["title"], "icon": fb_icon, "color": fb_color,
                "description": "Conteúdo completo em produção — por enquanto, os esquemas e o resumo de cada tópico.",
                "topics": []}
        base.update({k: v for k, v in (ca or {}).items() if v})
        ca = base
        em_producao = not any(t.get("blocks") or t.get("questions") for t in ca["topics"])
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
        ct = ctopics.get(t["id"], {}) if bioq else ctopics[t["id"]]
        label = "Tópico %02d" % (i + 1)
        qs = []
        for q in (ct.get("questions", []) if bioq else ct["questions"]):
            qn += 1
            qid = "q%d" % qn
            opts = "\n".join(
                fill(OPTION_CORRECT if k == q["a"] else OPTION, q_id=qid, opt_text=esc(o))
                for k, o in enumerate(q["opts"]))
            qs.append(fill(QUESTION, q_id=qid, q_number=qn, q_text=esc(q["q"]), options=opts,
                           q_explanation=esc(q.get("why", "") if bioq else q["why"])))
        if qs or not bioq:
            groups.append(fill(QUESTION_GROUP, topic_label=label, topic_title=esc(t["title"]), questions="\n".join(qs)))

        cblocks = ct.get("blocks", [])
        blocks = []
        for k, im in enumerate(t.get("images", [])):
            if bioq:
                texto = cblocks[k]["texto"] if k < len(cblocks) and cblocks[k].get("texto") else im.get("conteudo", "")
            else:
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
    if em_producao:
        kicker_parts.append("conteúdo em produção")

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
                question_groups="\n".join(groups) if groups else NO_QUESTIONS,
                topics_html="\n".join(topic_html))
    with open(os.path.join(ROOT, "%s.html" % slug), "w", encoding="utf-8", newline="\n") as f:
        f.write(page)

    card_meta = " · ".join([plural(n_top, "tópico", "tópicos")] + ([vid_meta] if vid_meta else []) +
                           ["em produção" if em_producao else plural(qn, "questão", "questões")])
    search = [ma["title"]] + [t["title"] for t in topics]
    if bioq:
        search = [TOLERANT[secao][2].lower()] + search + [im["title"] for t in topics for im in t.get("images", [])]
    card = fill(CARD,
                href="%s.html" % slug, slug=slug,
                search_text=attr(" ".join(search)),
                color=ca["color"], icon=ca["icon"], title=esc(ma["title"]),
                description=esc("; ".join(t["title"] for t in topics)),
                meta=card_meta)
    if not has_video and os.path.exists(os.path.join(ROOT, "..", "videos", "%s.mp4" % slug)):
        print("  nota: %s.mp4 existe em ../videos, mas a página procura em site/videos/" % slug)
    return card, qn, has_video, bool(chaps)


# ---------------------------------------------------------------- bioquímica
# Ícone/cor de reserva enquanto conteudo.json ainda não tem a aula (conteudo.json tem prioridade)
BIOQ_FALLBACK = {
    "bioq05": ("🧈", "#FBE3A0"),   # lipídeos — amarelo
    "bioq06": ("🍊", "#F9C6B8"),   # vitaminas — salmão
    "bioq07": ("🔄", "#DCD6F7"),   # introdução ao metabolismo — lilás
    "bioq08": ("🍬", "#F8D7DE"),   # glicólise — rosa
    "bioq09": ("⚡", "#BFE8D3"),   # Krebs e cadeia respiratória — menta
}

# ---------------------------------------------------------------- citologia
CITO_FALLBACK = {
    "cito01": ("🔬", "#DCE9F8"),   # estrutura geral das células
    "cito02": ("🧫", "#BFE8D3"),   # organelas
    "cito03": ("🧬", "#DCD6F7"),   # ciclo e divisão celular
    "cito04": ("🥚", "#F9C6B8"),   # gametogênese
    "cito05": ("👶", "#FBE3A0"),   # desenvolvimento embrionário e placenta
    "cito06": ("🧱", "#F8D7DE"),   # histologia
}

# ---------------------------------------------------------------- fisiologia · prova final
FF_FALLBACK = {
    "ff01": ("⚡", "#DCE9F8"),   # homeostase, membrana e bioeletricidade
    "ff02": ("🧠", "#E8DDF6"),   # sistema nervoso central
    "ff03": ("💪", "#F6DADA"),   # contração muscular
    "ff04": ("🫀", "#F8D7DE"),   # fisiologia circulatória e cardíaca
}

# seções com página tolerante (conteúdo pode faltar): id -> (fallback, padrão, kicker)
TOLERANT = {
    "bioquimica": (BIOQ_FALLBACK, ("🧪", "#E3F0D8"), "Bioquímica"),
    "citologia": (CITO_FALLBACK, ("🔬", "#DCE9F8"), "Citologia"),
    "fisiofinal": (FF_FALLBACK, ("🫀", "#DCE9F8"), "Fisiologia · Prova final"),
}


# ---------------------------------------------------------------- anatomia
# Ícone/cor de reserva enquanto conteudo.json ainda não tem a aula
ANAT_FALLBACK = {
    "anat-esqueletico": ("🦴", "#F1E6D6"),
    "anat-articular": ("🦵", "#E2EAF6"),
    "anat-muscular": ("💪", "#F6DADA"),
    "anat-nervoso": ("🧠", "#E8DDF6"),
    "anat-cardiovascular": ("🫀", "#F8D7DE"),
    "anat-respiratorio": ("🫁", "#D7EDF1"),
    "anat-digestorio": ("🍎", "#E3F0D8"),
    "anat-urinario": ("💧", "#DCE9F8"),
}

SECTION = """      <!-- SECAO:START {{sec_id}} -->
      <section id="{{sec_id}}" data-secao class="secao scroll-mt-6">
        <div class="anim-up mb-6 flex flex-wrap items-end justify-between gap-x-6 gap-y-3" style="--d:200ms">
          <div class="min-w-0">
            <div class="flex items-center gap-2 text-[11px] font-semibold uppercase tracking-wider {{sec_accent}}"><span class="h-1.5 w-1.5 rounded-full {{sec_dot}}"></span>{{sec_kicker}}</div>
            <h2 class="mt-2 text-[26px] font-semibold leading-tight tracking-tight sm:text-4xl">{{sec_title}}</h2>
            <p class="mt-2 text-sm leading-relaxed text-neutral-500">{{sec_subtitle}}</p>
          </div>
          <span class="shrink-0 rounded-full bg-neutral-100 px-3 py-1 text-[11px] font-medium uppercase tracking-wider text-neutral-500"><span data-contagem>{{sec_count}}</span> <span data-rotulo>{{sec_count_label}}</span></span>
        </div>
{{sec_extra}}
        <div class="card-grid grid grid-cols-2 gap-3 sm:gap-4 md:grid-cols-3 lg:grid-cols-4">
{{cards}}
        </div>
      </section>
      <!-- SECAO:END {{sec_id}} -->"""

SEC_STYLE = {
    "anatomia": ("text-rose-600", "bg-rose-500", "Prova prática · feita"),
    "fisiologia": ("text-blue-600", "bg-blue-500", "Prova teórica"),
    "bioquimica": ("text-emerald-600", "bg-emerald-500", "Prova teórica"),
    "citologia": ("text-violet-600", "bg-violet-500", "Prova teórica"),
    "fisiofinal": ("text-sky-600", "bg-sky-500", "Prova final · próxima"),
}
SECAO_PADRAO = {"bioquimica": {"id": "bioquimica", "title": "Bioquímica", "subtitle": "Revisão para a prova teórica"},
                "citologia": {"id": "citologia", "title": "Citologia, Embriologia e Histologia",
                              "subtitle": "Revisão para a prova teórica"},
                "fisiofinal": {"id": "fisiofinal", "title": "Fisiologia · Prova final",
                               "subtitle": "Aprofundamento das aulas 01–04 (nível Guyton)"}}

SIMULADO = """        <!-- Simulado da prova prática -->
        <div id="simulado" class="sim anim-up mb-8 overflow-hidden rounded-2xl bg-neutral-900 p-5 text-white sm:p-7" style="--d:260ms">
          <div class="flex flex-col gap-5 sm:flex-row sm:items-center sm:justify-between">
            <div class="max-w-md">
              <div class="flex items-center gap-2 text-[11px] font-semibold uppercase tracking-wider text-rose-300">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" class="h-3.5 w-3.5"><circle cx="12" cy="13" r="8"/><path d="M12 9v4l2.5 2.5M9 2h6"/></svg>
                Simulado da prova prática
              </div>
              <p class="mt-2 text-lg font-semibold leading-snug sm:text-xl">Sorteie 3 sistemas e identifique tudo em 10 minutos</p>
              <p class="mt-1.5 text-xs leading-relaxed text-neutral-400">Igual ao dia da prova: 3 dos 8 sistemas, cronômetro correndo. Abra cada sistema e faça o <span class="text-neutral-200">Teste de identificação</span> — o tempo continua contando entre as páginas.</p>
            </div>
            <div class="sm:w-48 sm:text-right">
              <div id="sim-time" class="font-mono text-5xl font-semibold tabular-nums tracking-tight sm:text-6xl">10:00</div>
              <div class="mt-3 h-1 overflow-hidden rounded-full bg-white/15"><div id="sim-bar" class="sim-bar h-full rounded-full bg-rose-400" style="width:100%"></div></div>
              <div id="sim-status" class="mt-2 text-[11px] font-medium uppercase tracking-wider text-neutral-500">pronto para sortear</div>
            </div>
          </div>
          <div id="sim-picks" class="mt-6 grid grid-cols-1 gap-2 sm:grid-cols-3">
            <div class="sim-pick sim-pick-empty">?</div>
            <div class="sim-pick sim-pick-empty">?</div>
            <div class="sim-pick sim-pick-empty">?</div>
          </div>
          <div class="mt-5 flex flex-wrap gap-2">
            <button type="button" id="sim-draw" class="rounded-full bg-white px-5 py-2.5 text-sm font-semibold text-neutral-900 transition hover:bg-neutral-200 active:scale-95">Sortear 3 sistemas</button>
            <button type="button" id="sim-toggle" hidden class="rounded-full border border-white/25 px-4 py-2.5 text-sm font-medium transition hover:bg-white/10">Pausar</button>
            <button type="button" id="sim-reset" hidden class="rounded-full border border-white/25 px-4 py-2.5 text-sm font-medium transition hover:bg-white/10">Reiniciar</button>
            <button type="button" id="sim-clear" hidden class="ml-auto rounded-full px-3 py-2.5 text-xs font-medium text-neutral-400 transition hover:text-white">Encerrar</button>
          </div>
          <script type="application/json" id="sim-data">{{sim_json}}</script>
        </div>"""

SYS_CHIP = """          <a href="{{href}}" class="{{cls}} flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full border px-3 py-1.5 text-xs font-medium transition"{{cur}}><span>{{icon}}</span>{{label}}</a>"""
CHIP_ON = "border-neutral-900 bg-neutral-900 text-white"
CHIP_OFF = "border-neutral-200 bg-white text-neutral-600 hover:border-neutral-400 hover:text-neutral-900"

PREVNEXT = """          <a href="{{href}}" class="group flex min-w-0 flex-1 flex-col rounded-2xl border border-neutral-200 p-4 transition hover:border-neutral-400 {{align}}">
            <span class="text-[11px] font-medium uppercase tracking-wider text-neutral-400">{{label}}</span>
            <span class="mt-1 truncate text-sm font-semibold text-neutral-900">{{title}}</span>
          </a>"""

ANAT_TOPIC = """          <!-- TOPIC:START -->
          <article id="{{topic_id}}" class="reveal scroll-mt-4 rounded-xl bg-white">
            <header class="px-4 py-4 sm:px-5">
              <div>
                <div class="text-[11px] font-medium uppercase tracking-wider text-neutral-400">{{topic_label}}</div>
                <h3 class="mt-0.5 text-base font-medium">{{topic_title}}</h3>
              </div>
            </header>
            <div class="space-y-6 border-t border-neutral-100 px-4 pb-6 pt-5 sm:px-5">
{{blocks}}
{{tips_box}}
{{casa_box}}
{{fotos_html}}
{{ident_html}}
            </div>
          </article>
          <!-- TOPIC:END -->"""

CASA_BOX = """
              <div class="rounded-xl border border-teal-200 bg-teal-50/70 p-4">
                <div class="mb-2 flex items-center gap-1.5 text-[11px] font-medium uppercase tracking-wider text-teal-700">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="h-3.5 w-3.5"><path d="M3 11l9-7 9 7"/><path d="M5 10v10h14V10"/><path d="M10 20v-6h4v6"/></svg>
                  Como estudar em casa
                </div>
                <ul class="space-y-1.5 text-sm text-neutral-700">
{{items}}
                </ul>
              </div>"""

CASA_ITEM = """                  <li class="flex gap-2"><span class="text-teal-500">→</span><span>{{item_html}}</span></li>"""

FOTOS = """
              <div>
                <div class="mb-3 flex items-baseline justify-between gap-3">
                  <div class="text-[11px] font-medium uppercase tracking-wider text-neutral-500">Fotos reais</div>
                  <span class="text-[11px] text-neutral-400">toque para ampliar</span>
                </div>
                <div class="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
{{items}}
                </div>
              </div>"""

FOTO = """                  <figure class="min-w-0">
                    <button type="button" class="lb-open skel block aspect-[4/3] w-full overflow-hidden rounded-xl" data-full="{{src}}" data-cap="{{cap}}" data-credit="{{credit}}" data-fonte="{{fonte}}" aria-label="Ampliar: {{cap}}">
                      <img src="{{src}}" alt="{{cap}}" loading="lazy" decoding="async" class="h-full w-full object-cover transition duration-300 hover:scale-[1.03]" onerror="this.parentNode.classList.remove('skel');this.parentNode.classList.add('img-fallback');this.style.display='none'">
                    </button>
                    <figcaption class="mt-1.5 text-xs leading-snug text-neutral-700">{{cap_html}}<span class="mt-0.5 block break-words text-[10px] leading-snug text-neutral-400">{{credit_html}}</span></figcaption>
                  </figure>"""

IDENT = """
              <div class="idq rounded-xl border border-neutral-200 p-4" data-idq>
                <div class="mb-4 flex flex-wrap items-start justify-between gap-3">
                  <div class="min-w-0">
                    <div class="text-[11px] font-medium uppercase tracking-wider text-violet-600">Teste de identificação</div>
                    <div class="mt-0.5 text-sm font-medium text-neutral-900">{{title}}</div>
                    <p class="mt-1 text-xs text-neutral-500">Diga o nome de cada número em voz alta e toque para conferir.</p>
                  </div>
                  <button type="button" class="idq-all shrink-0 rounded-full border border-neutral-300 px-3 py-1.5 text-xs font-medium text-neutral-700 transition hover:border-neutral-900 hover:text-neutral-900">Revelar todos</button>
                </div>
                <div class="flex flex-col gap-4 sm:flex-row sm:items-start sm:gap-6">
                  <button type="button" class="lb-open skel block w-full shrink-0 overflow-hidden rounded-xl border border-neutral-200 bg-white sm:w-[300px] lg:w-[380px]" data-full="{{img}}" data-cap="{{title_attr}}" aria-label="Ampliar figura do teste">
                    <img src="{{img}}" alt="Figura numerada: {{title_attr}}" loading="lazy" decoding="async" class="h-auto w-full bg-white" onerror="this.parentNode.classList.remove('skel');this.parentNode.classList.add('img-fallback','aspect-video');this.style.display='none'">
                  </button>
                  <ol class="grid min-w-0 flex-1 grid-cols-1 gap-1.5 min-[460px]:grid-cols-2 sm:grid-cols-1 lg:grid-cols-2">
{{items}}
                  </ol>
                </div>
                <div class="mt-3 text-right text-[11px] text-neutral-400"><span class="idq-count">0</span>/{{n}} revelados</div>
              </div>"""

IDENT_ITEM = """                    <li><button type="button" class="idq-item flex w-full items-center gap-3 rounded-lg border border-neutral-200 px-3 py-2 text-left text-sm transition hover:border-neutral-400" aria-pressed="false"><span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-neutral-900 text-[11px] font-semibold text-white">{{n}}</span><span class="idq-name min-w-0">{{name}}</span></button></li>"""

NO_QUESTIONS = """            <div class="rounded-2xl border border-dashed border-neutral-300 p-6 text-center text-sm text-neutral-400">Questões em produção.</div>"""


def chip_label(title):
    t = re.sub(r"^Sistema\s+", "", title)
    return t[:1].upper() + t[1:]


def anat_meta(ma, ca):
    icon, color = ANAT_FALLBACK.get(ma["slug"], ("🦴", "#ECECEC"))
    if ca:
        icon, color = ca.get("icon", icon), ca.get("color", color)
    return icon, color


def build_anat(ma, ca, caps, tpl, fotos, ident, siblings):
    """Página de um sistema de anatomia. ca pode ser None (conteúdo ainda em produção)."""
    slug = ma["slug"]
    topics = ma["topics"]
    ctopics = {t["id"]: t for t in (ca or {}).get("topics", [])}
    icon, color = anat_meta(ma, ca)

    video_rel = "videos/%s.mp4" % slug
    has_video = os.path.exists(os.path.join(ROOT, video_rel))
    video_html = fill(VIDEO, video_src=video_rel, poster_src="img/poster-%s.jpg" % slug) if has_video else VIDEO_PLACEHOLDER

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

    groups, topic_html = [], []
    qn = n_fotos = n_ident = 0
    for i, t in enumerate(topics):
        ct = ctopics.get(t["id"], {})
        label = "Tópico %02d" % (i + 1)
        qs = []
        for q in ct.get("questions", []):
            qn += 1
            qid = "q%d" % qn
            opts = "\n".join(
                fill(OPTION_CORRECT if k == q["a"] else OPTION, q_id=qid, opt_text=esc(o))
                for k, o in enumerate(q["opts"]))
            qs.append(fill(QUESTION, q_id=qid, q_number=qn, q_text=esc(q["q"]), options=opts,
                           q_explanation=esc(q.get("why", ""))))
        if qs:
            groups.append(fill(QUESTION_GROUP, topic_label=label, topic_title=esc(t["title"]), questions="\n".join(qs)))

        cblocks = ct.get("blocks", [])
        blocks = []
        for k, im in enumerate(t["images"]):
            texto = cblocks[k]["texto"] if k < len(cblocks) and cblocks[k].get("texto") else im.get("conteudo", "")
            para = '<strong class="font-semibold text-neutral-900">%s.</strong> %s' % (esc(im["title"]), rich(texto))
            blocks.append(fill(BLOCK, img_src=attr(im["img"]), img_alt=attr(im["title"]), paragraph_html=para))
        tips = ct.get("tips", [])
        tips_box = fill(TIPS_BOX, tips="\n".join(fill(TIP, tip_html=rich(x, "font-semibold")) for x in tips)) if tips else ""
        casa = ct.get("casa", [])
        casa_box = fill(CASA_BOX, items="\n".join(fill(CASA_ITEM, item_html=rich(x, "font-semibold")) for x in casa)) if casa else ""

        fl = [f for f in (fotos.get(t["id"]) or []) if f.get("src")]
        n_fotos += len(fl)
        fotos_html = ""
        if fl:
            fitems = []
            for f in fl:
                cred = esc(f.get("credito", ""))
                if f.get("fonte"):
                    cred += (' · ' if cred else '') + '<a href="%s" target="_blank" rel="noopener" class="underline decoration-neutral-300 underline-offset-2 hover:text-neutral-700">fonte</a>' % attr(f["fonte"])
                fitems.append(fill(FOTO, src=attr(f["src"]), cap=attr(f.get("legenda", "")), credit=attr(f.get("credito", "")),
                                   fonte=attr(f.get("fonte", "")), cap_html=esc(f.get("legenda", "")), credit_html=cred))
            fotos_html = fill(FOTOS, items="\n".join(fitems))

        iq = ident.get(t["id"])
        ident_html = ""
        if iq and iq.get("img") and iq.get("itens"):
            n_ident += 1
            title = iq.get("title") or t["title"]
            ident_html = fill(IDENT, title=esc(title), title_attr=attr(title), img=attr(iq["img"]), n=len(iq["itens"]),
                              items="\n".join(fill(IDENT_ITEM, n=k + 1, name=esc(x)) for k, x in enumerate(iq["itens"])))

        topic_html.append(fill(ANAT_TOPIC, topic_id=attr(t["id"]), topic_label=label, topic_title=esc(t["title"]),
                               blocks="\n".join(blocks), tips_box=tips_box, casa_box=casa_box,
                               fotos_html=fotos_html, ident_html=ident_html))

    n_top = len(topics)
    if has_video and chaps:
        total = max(s + d for s, d in chaps)
        vid_meta = "%d min" % max(1, math.ceil(total / 60))
    elif has_video:
        vid_meta = None
    else:
        vid_meta = "vídeo em breve"
    kicker = ca["kicker"] if ca and ca.get("kicker") else "Anatomia"
    kicker_parts = [kicker, plural(n_top, "tópico", "tópicos")] + ([vid_meta] if vid_meta else [])
    if not ca:
        kicker_parts.append("conteúdo em produção")

    # navegação entre sistemas
    pos = [s["slug"] for s in siblings].index(slug)
    chips = []
    for s in siblings:
        on = s["slug"] == slug
        chips.append(fill(SYS_CHIP, href="%s.html" % s["slug"], cls=CHIP_ON if on else CHIP_OFF,
                          cur=' aria-current="page"' if on else "", icon=s["icon"], label=esc(chip_label(s["title"]))))
    pn = []
    if pos > 0:
        p = siblings[pos - 1]
        pn.append(fill(PREVNEXT, href="%s.html" % p["slug"], align="items-start text-left", label="← Anterior",
                       title=esc("%s %s" % (p["icon"], p["title"]))))
    else:
        pn.append('          <div class="hidden flex-1 sm:block"></div>')
    if pos < len(siblings) - 1:
        n = siblings[pos + 1]
        pn.append(fill(PREVNEXT, href="%s.html" % n["slug"], align="items-end text-right", label="Próximo →",
                       title=esc("%s %s" % (n["icon"], n["title"]))))

    page = fill(tpl,
                page_title=attr("%s · divando com Jadynha" % ma["title"]),
                page_slug=slug,
                lesson_short=esc(ca["short"] if ca and ca.get("short") else ma["title"]),
                system_chips="\n".join(chips),
                video_html=video_html,
                chapter_segs="\n".join(segs),
                chapter_items="\n".join(items),
                lesson_kicker=esc(" · ".join(kicker_parts)),
                lesson_title=esc(ca["title"] if ca and ca.get("title") else ma["title"]),
                lesson_description=esc(ca["description"] if ca and ca.get("description") else
                                       "Conteúdo completo em produção — por enquanto, os esquemas e o resumo de cada tópico."),
                question_count=qn,
                question_groups="\n".join(groups) if groups else NO_QUESTIONS,
                topics_html="\n".join(topic_html),
                prev_next="\n".join(pn))
    with open(os.path.join(ROOT, "%s.html" % slug), "w", encoding="utf-8", newline="\n") as f:
        f.write(page)

    meta_parts = [plural(n_top, "tópico", "tópicos")] + ([vid_meta] if vid_meta else [])
    meta_parts.append(plural(qn, "questão", "questões") if ca else "em produção")
    card = fill(CARD,
                href="%s.html" % slug, slug=slug,
                search_text=attr(" ".join(["anatomia", ma["title"]] + [t["title"] for t in topics] +
                                          [im["title"] for t in topics for im in t["images"]])),
                color=color, icon=icon, title=esc(ma["title"]),
                description=esc("; ".join(t["title"] for t in topics)),
                meta=" · ".join(meta_parts))
    return card, qn, has_video, bool(chaps), n_fotos, n_ident

def main():
    mani = load("data/manifesto.json")
    cont = load("data/conteudo.json")
    caps = load("data/capitulos.json")
    fotos = load("data/fotos.json") or {}
    ident = load("data/identifique.json") or {}
    tpl_index = load("templates/index.tpl.html")
    tpl_aula = load("templates/aula.tpl.html")
    tpl_anat = load("templates/anatomia.tpl.html")
    if not all([mani, cont, tpl_index, tpl_aula, tpl_anat]):
        sys.exit("faltam arquivos de entrada (manifesto, conteudo ou templates)")
    caulas = {a["slug"]: a for a in cont["aulas"]}

    # seções na ordem de exibição (anatomia primeiro), mesmo que o manifesto liste diferente
    secoes = mani.get("secoes") or [{"id": "fisiologia", "title": "Fisiologia Humana e Biofísica", "subtitle": ""}]
    known = {s["id"] for s in secoes}
    for ma in mani["aulas"]:   # aula de uma seção que ainda não está em "secoes": cria a seção
        sid = ma.get("secao", "fisiologia")
        if sid not in known:
            known.add(sid)
            secoes.append(SECAO_PADRAO.get(sid, {"id": sid, "title": sid.capitalize(), "subtitle": ""}))
    secoes = sorted(secoes, key=lambda s: SECTION_ORDER.index(s["id"]) if s["id"] in SECTION_ORDER else 99)
    by_sec = {s["id"]: [] for s in secoes}
    for ma in mani["aulas"]:
        by_sec.setdefault(ma.get("secao", "fisiologia"), []).append(ma)

    anat = by_sec.get("anatomia", [])
    siblings = [dict(slug=ma["slug"], title=ma["title"], icon=anat_meta(ma, caulas.get(ma["slug"]))[0]) for ma in anat]

    sections, total = [], 0
    for sec in secoes:
        cards = []
        for ma in by_sec.get(sec["id"], []):
            if sec["id"] == "anatomia":
                ca = caulas.get(ma["slug"])
                card, qn, has_video, has_caps, nf, ni = build_anat(ma, ca, caps, tpl_anat, fotos, ident, siblings)
                print("%-20s %2d questões  vídeo: %-3s capítulos: %-3s fotos: %2d  identificação: %d%s" % (
                    ma["slug"], qn, "sim" if has_video else "não", "sim" if has_caps else "não", nf, ni,
                    "" if ca else "  (sem conteudo.json: página em produção)"))
            elif sec["id"] in TOLERANT:
                ca = caulas.get(ma["slug"])
                card, qn, has_video, has_caps = build_lesson(ma, ca, caps, tpl_aula, sec["id"])
                print("%-20s %2d questões  vídeo: %-3s capítulos: %-3s%s" % (
                    ma["slug"], qn, "sim" if has_video else "não", "sim" if has_caps else "não",
                    "" if ca else "  (sem conteudo.json: página em produção)"))
            else:
                if ma["slug"] not in caulas:
                    sys.exit("conteudo.json não tem a aula %s" % ma["slug"])
                card, qn, has_video, has_caps = build_lesson(ma, caulas[ma["slug"]], caps, tpl_aula)
                print("%-20s %2d questões  vídeo: %-3s capítulos: %s" % (
                    ma["slug"], qn, "sim" if has_video else "não", "sim" if has_caps else "não"))
            cards.append(card)
        if not cards:
            continue
        total += len(cards)
        accent, dot, kicker = SEC_STYLE.get(sec["id"], ("text-neutral-500", "bg-neutral-400", "Matéria"))
        extra = ""
        if sec["id"] == "anatomia":
            sim = [dict(slug=s["slug"], title=s["title"], icon=s["icon"], href="%s.html" % s["slug"]) for s in siblings]
            extra = fill(SIMULADO, sim_json=json.dumps(sim, ensure_ascii=False).replace("</", "<\\/"))
        sections.append(fill(SECTION, sec_id=attr(sec["id"]), sec_accent=accent, sec_dot=dot, sec_kicker=esc(kicker),
                             sec_title=esc(sec["title"]), sec_subtitle=esc(sec.get("subtitle", "")),
                             sec_count=len(cards), sec_count_label="aula" if len(cards) == 1 else "aulas", sec_extra=extra, cards="\n".join(cards)))

    index = fill(tpl_index, site_title=esc(SITE_TITLE), site_subtitle=esc(SITE_SUBTITLE),
                 lesson_count=total, sections="\n\n".join(sections))
    with open(os.path.join(ROOT, "index.html"), "w", encoding="utf-8", newline="\n") as f:
        f.write(index)
    print("index.html: %d cards em %d seções" % (total, len(sections)))


if __name__ == "__main__":
    main()


# Recompila o CSS do Tailwind (classes usadas nas páginas) — sem CDN em produção
if __name__ == '__main__':
    import subprocess as _sp, os as _os
    _tw = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '.tw')
    if _os.path.isdir(_tw):
        _sp.run('npx tailwindcss -i in.css -o ../tw.css --minify', cwd=_tw, shell=True, check=False, capture_output=True)
        print('tw.css recompilado')
