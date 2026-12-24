"""Auditoria visual e de layout em 3 larguras (360, 768, 1280 px) + silhuetas.png.

Uso:
    python .agents/skills/modo-estilo/scripts/auditar.py docs/index.html docs/churn/index.html --saida design/provas/teste
"""

from __future__ import annotations

import argparse
import functools
import glob
import http.server
import json
import os
import re
import socketserver
import sys
import threading
from pathlib import Path
from typing import Any

VIEWPORTS = (
    ("360", 360, 800),
    ("768", 768, 1024),
    ("1280", 1280, 900),
)

BANNED_FONTS = ("inter", "roboto", "arial", "open sans", "space grotesk")

AUDIT_JS = r"""
() => {
  const errors = [];
  const warnings = [];

  const vw = window.innerWidth;
  const docScrollW = document.documentElement.scrollWidth;
  if (docScrollW > vw + 2) {
    errors.push({
      tipo: 'overflow_pagina',
      local: 'documentElement',
      detalhe: `scrollWidth (${docScrollW}px) > innerWidth (${vw}px)`
    });
  }

  function parseRGB(str) {
    if (!str) return null;
    const m = str.match(/rgba?\((\d+),\s*(\d+),\s*(\d+)(?:,\s*([\d.]+))?\)/);
    if (!m) return null;
    return {
      r: Number(m[1]),
      g: Number(m[2]),
      b: Number(m[3]),
      a: m[4] === undefined ? 1 : Number(m[4]),
    };
  }

  function luminance({ r, g, b }) {
    const ch = [r, g, b].map((v) => {
      const s = v / 255;
      return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
    });
    return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2];
  }

  function contrastRatio(c1, c2) {
    const l1 = luminance(c1);
    const l2 = luminance(c2);
    return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
  }

  function effectiveBg(el) {
    let cur = el;
    while (cur && cur.nodeType === 1) {
      const bg = parseRGB(getComputedStyle(cur).backgroundColor);
      if (bg && bg.a >= 0.85) return bg;
      cur = cur.parentElement;
    }
    return { r: 255, g: 255, b: 255, a: 1 };
  }

  function describeEl(el) {
    const tag = el.tagName.toLowerCase();
    const id = el.id ? '#' + el.id : '';
    const cls = typeof el.className === 'string' && el.className.trim()
      ? '.' + el.className.trim().split(/\s+/).slice(0, 2).join('.')
      : '';
    const txt = (el.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 40);
    return `${tag}${id}${cls}${txt ? ` "${txt}"` : ''}`;
  }

  const emojiRe = /[\u{1F300}-\u{1FAFF}\u{2600}-\u{26FF}]/u;
  const fontsSeen = new Set();

  const candidates = document.querySelectorAll(
    'h1, h2, h3, h4, p, a, button, td, th, li, span, div, label'
  );

  let contrastChecked = 0;
  for (const el of candidates) {
    if (el.classList.contains('sr-only') || el.getAttribute('aria-hidden') === 'true') continue;
    const rect = el.getBoundingClientRect();
    if (rect.width <= 1 || rect.height <= 1) continue;
    const style = getComputedStyle(el);
    if (style.visibility === 'hidden' || style.display === 'none' || Number(style.opacity) === 0) {
      continue;
    }

    const ownText = Array.from(el.childNodes)
      .filter((n) => n.nodeType === 3)
      .map((n) => n.textContent.trim())
      .join(' ')
      .trim();

    if (!ownText) continue;

    // 1. Horizontal overflow inside text containers (skip intentional scroll wrappers)
    const ox = style.overflowX;
    const isScrollable = ox === 'auto' || ox === 'scroll';
    if (!isScrollable && el.clientWidth > 0 && el.scrollWidth > el.clientWidth + 2) {
      // Ignore plotly SVG internal nodes
      if (!el.closest('.js-plotly-plot')) {
        errors.push({
          tipo: 'texto_vazando_caixa',
          local: describeEl(el),
          detalhe: `scrollWidth (${el.scrollWidth}px) > clientWidth (${el.clientWidth}px)`
        });
      }
    }

    // 2. Vertical clipping on fixed-height hidden-overflow boxes
    if (style.overflowY === 'hidden' && el.clientHeight > 0 && el.scrollHeight > el.clientHeight + 3) {
      if (!el.closest('.js-plotly-plot')) {
        errors.push({
          tipo: 'texto_cortado_vertical',
          local: describeEl(el),
          detalhe: `scrollHeight (${el.scrollHeight}px) > clientHeight (${el.clientHeight}px)`
        });
      }
    }

    // 3. Collect primary font family
    const primaryFont = (style.fontFamily || '').split(',')[0].replace(/['"]/g, '').trim().toLowerCase();
    if (primaryFont) fontsSeen.add(primaryFont);

    // 4. Emoji check in UI headings / nav / buttons
    if (['H1', 'H2', 'H3', 'A', 'BUTTON'].includes(el.tagName) && emojiRe.test(ownText)) {
      warnings.push({
        tipo: 'emoji_icone',
        local: describeEl(el),
        detalhe: 'Emoji detectado em elemento de interface'
      });
    }

    // 5. Paragraph line-length check (~75ch guideline -> warn above ~760px on desktop)
    if (el.tagName === 'P' && ownText.length > 90 && rect.width > 760) {
      warnings.push({
        tipo: 'paragrafo_largo',
        local: describeEl(el),
        detalhe: `largura ${Math.round(rect.width)}px (> 760px; alvo ~75ch)`
      });
    }

    // 6. WCAG AA contrast check (sample up to 120 leaf text elements)
    if (contrastChecked < 120 && !el.closest('.js-plotly-plot')) {
      const fg = parseRGB(style.color);
      const bg = effectiveBg(el);
      if (fg && bg) {
        contrastChecked++;
        const ratio = contrastRatio(fg, bg);
        const fontSize = parseFloat(style.fontSize) || 14;
        const weight = parseInt(style.fontWeight, 10) || 400;
        const isLarge = fontSize >= 24 || (fontSize >= 18.66 && weight >= 700);
        const minRatio = isLarge ? 3.0 : 4.5;
        if (ratio < minRatio) {
          errors.push({
            tipo: 'contraste_baixo',
            local: describeEl(el),
            detalhe: `contraste ${ratio.toFixed(2)}:1 < ${minRatio}:1`
          });
        }
      }
    }
  }

  // Check prefers-reduced-motion presence in loaded CSS
  let hasReducedMotion = false;
  for (const sheet of Array.from(document.styleSheets)) {
    try {
      for (const rule of Array.from(sheet.cssRules || [])) {
        if (rule.cssText && rule.cssText.includes('prefers-reduced-motion')) {
          hasReducedMotion = true;
          break;
        }
      }
    } catch (_) {
      // Cross-origin stylesheet
    }
  }
  if (!hasReducedMotion) {
    warnings.push({
      tipo: 'sem_reduced_motion',
      local: 'stylesheets',
      detalhe: 'Nenhuma regra @media (prefers-reduced-motion) encontrada no CSS local'
    });
  }

  return {
    errors,
    warnings,
    fonts: Array.from(fontsSeen),
  };
}
"""


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        return


def _start_static_server(root_dir: Path) -> tuple[http.server.ThreadingHTTPServer, int]:
    handler = functools.partial(_QuietHandler, directory=str(root_dir))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    httpd.daemon_threads = True
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, port


def _slug_for_path(file_path: Path, serve_root: Path) -> str:
    rel = file_path.resolve().relative_to(serve_root.resolve()).as_posix()
    clean = rel.replace("/index.html", "").replace(".html", "")
    # Keep short readable slug (last 2 segments if deeply nested)
    parts = [p for p in clean.split("/") if p]
    short = "_".join(parts[-2:]) if len(parts) > 2 else "_".join(parts)
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", short)
    return slug.strip("_") or "index"


def _launch_browser(p: Any) -> tuple[Any, str]:
    for channel in ("msedge", "chrome"):
        try:
            return p.chromium.launch(channel=channel, headless=True), f"chromium ({channel})"
        except Exception:
            continue
    return p.chromium.launch(headless=True), "chromium (bundled)"


def _build_silhouettes(desktop_shots: list[tuple[str, Path]], out_path: Path) -> bool:
    try:
        from PIL import Image, ImageDraw, ImageFilter
    except ImportError:
        return False

    if not desktop_shots:
        return False

    thumb_w, thumb_h = 420, 560
    pad = 24
    header_h = 36
    cols = min(3, len(desktop_shots))
    rows = (len(desktop_shots) + cols - 1) // cols

    canvas = Image.new(
        "L",
        (cols * thumb_w + (cols + 1) * pad, rows * (thumb_h + header_h) + (rows + 1) * pad),
        color=240,
    )
    draw = ImageDraw.Draw(canvas)

    for idx, (label, shot_path) in enumerate(desktop_shots):
        r = idx // cols
        c = idx % cols
        x = pad + c * (thumb_w + pad)
        y = pad + r * (thumb_h + header_h + pad)

        with Image.open(shot_path) as img:
            gray = img.convert("L")
            # Crop top viewport-weighted region to compare composition clearly
            crop_h = min(gray.height, int(gray.width * (thumb_h / thumb_w)))
            cropped = gray.crop((0, 0, gray.width, crop_h)).resize(
                (thumb_w, thumb_h), Image.Resampling.LANCZOS
            )
            blurred = cropped.filter(ImageFilter.GaussianBlur(radius=9))

        draw.text((x, y + 8), label, fill=30)
        canvas.paste(blurred, (x, y + header_h))
        draw.rectangle([x, y + header_h, x + thumb_w, y + header_h + thumb_h], outline=120, width=1)

    canvas.save(out_path)
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Auditoria visual e estrutural do Modo Estilo.")
    parser.add_argument("paginas", nargs="+", help="Arquivos HTML (aceita globs) ou URLs.")
    parser.add_argument(
        "--saida",
        type=Path,
        default=Path("design/provas/ultima"),
        help="Diretório de saída para capturas, silhuetas.png e relatorio.json.",
    )
    parser.add_argument(
        "--raiz",
        type=Path,
        default=None,
        help="Diretório raiz servido via HTTP local (padrão: ancestral comum das páginas).",
    )
    args = parser.parse_args()

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print(
            "ERRO: Playwright não encontrado. Instale com: pip install playwright "
            "(ou uv pip install playwright).",
            file=sys.stderr,
        )
        return 2

    resolved_files: list[Path] = []
    for raw in args.paginas:
        matches = glob.glob(raw, recursive=True)
        if matches:
            resolved_files.extend(Path(m).resolve() for m in sorted(matches) if Path(m).is_file())
        elif Path(raw).is_file():
            resolved_files.append(Path(raw).resolve())

    if not resolved_files:
        print("ERRO: Nenhum arquivo HTML encontrado nos argumentos.", file=sys.stderr)
        return 2

    if args.raiz:
        serve_root = args.raiz.resolve()
    else:
        common = Path(os.path.commonpath([str(p.parent) for p in resolved_files]))
        serve_root = common

    args.saida.mkdir(parents=True, exist_ok=True)
    httpd, port = _start_static_server(serve_root)

    report: dict[str, Any] = {
        "serve_root": str(serve_root),
        "viewports": [v[0] for v in VIEWPORTS],
        "pages": {},
        "total_errors": 0,
        "total_warnings": 0,
    }
    desktop_shots: list[tuple[str, Path]] = []

    try:
        with sync_playwright() as p:
            browser, engine_label = _launch_browser(p)
            report["browser_engine"] = engine_label

            for html_file in resolved_files:
                slug = _slug_for_path(html_file, serve_root)
                rel_url = html_file.relative_to(serve_root).as_posix()
                url = f"http://127.0.0.1:{port}/{rel_url}"
                page_report: dict[str, Any] = {"url": rel_url, "viewports": {}}

                for vp_name, width, height in VIEWPORTS:
                    context = browser.new_context(viewport={"width": width, "height": height})
                    page = context.new_page()
                    console_errors: list[str] = []
                    failed_local: list[str] = []

                    page.on(
                        "pageerror",
                        lambda exc, buf=console_errors: buf.append(f"pageerror: {exc}"),
                    )
                    page.on(
                        "console",
                        lambda msg, buf=console_errors: buf.append(f"console.error: {msg.text}")
                        if msg.type == "error"
                        else None,
                    )
                    page.on(
                        "response",
                        lambda resp, buf=failed_local: buf.append(f"{resp.status} {resp.url}")
                        if resp.status >= 400 and f"127.0.0.1:{port}" in resp.url
                        else None,
                    )

                    page.goto(url, wait_until="load", timeout=25000)
                    try:
                        page.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")
                    except Exception:
                        pass
                    page.wait_for_timeout(700)

                    res = page.evaluate(AUDIT_JS)
                    errors = list(res["errors"])
                    warnings = list(res["warnings"])

                    for ce in console_errors:
                        errors.append({"tipo": "erro_js", "local": rel_url, "detalhe": ce})
                    for fl in failed_local:
                        errors.append({"tipo": "recurso_404", "local": rel_url, "detalhe": fl})

                    fonts = res["fonts"]
                    for banned in BANNED_FONTS:
                        if banned in fonts:
                            warnings.append(
                                {
                                    "tipo": "fonte_proibida",
                                    "local": rel_url,
                                    "detalhe": f"Fonte '{banned}' em uso",
                                }
                            )
                    if "instrument serif" in fonts and "plus jakarta sans" in fonts:
                        warnings.append(
                            {
                                "tipo": "dupla_substituta_ia",
                                "local": rel_url,
                                "detalhe": "Dupla Instrument Serif + Plus Jakarta Sans detectada",
                            }
                        )

                    shot_path = args.saida / f"{slug}_{vp_name}.png"
                    page.screenshot(path=str(shot_path), full_page=True)
                    if vp_name == "1280":
                        desktop_shots.append((slug, shot_path))

                    page_report["viewports"][vp_name] = {
                        "errors": errors,
                        "warnings": warnings,
                        "fonts": fonts,
                        "screenshot": shot_path.name,
                    }
                    report["total_errors"] += len(errors)
                    report["total_warnings"] += len(warnings)
                    context.close()

                report["pages"][slug] = page_report

            browser.close()
    finally:
        httpd.shutdown()

    sil_ok = _build_silhouettes(desktop_shots, args.saida / "silhuetas.png")
    report["silhuetas_generated"] = sil_ok

    (args.saida / "relatorio.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    print(
        f"Auditoria: {report['total_errors']} erros, {report['total_warnings']} avisos, "
        f"em 360/768/1280 px ({len(resolved_files)} página(s), engine={report.get('browser_engine')})"
    )
    if sil_ok:
        print(f"Silhuetas: {args.saida / 'silhuetas.png'}")
    for slug, pinfo in report["pages"].items():
        for vp_name, vp_data in pinfo["viewports"].items():
            if vp_data["errors"] or vp_data["warnings"]:
                print(
                    f"  [{slug} @ {vp_name}px] "
                    f"{len(vp_data['errors'])} ERRO(s), {len(vp_data['warnings'])} AVISO(s)"
                )
                for err in vp_data["errors"][:5]:
                    print(f"    ERRO  {err['tipo']}: {err['local']} -> {err['detalhe']}")
                for warn in vp_data["warnings"][:3]:
                    print(f"    AVISO {warn['tipo']}: {warn['local']} -> {warn['detalhe']}")

    return 1 if report["total_errors"] > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
