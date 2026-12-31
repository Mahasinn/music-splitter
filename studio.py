"""Identitas visual dan ilustrasi lokal untuk editor MusicSplitter."""
import math
import gradio as gr


def theme():
    colors = {
        "body_background_fill": "#0c1015", "body_text_color": "#eff4fa",
        "body_text_color_subdued": "#a0adbc", "background_fill_primary": "#151b23",
        "background_fill_secondary": "#1e2732", "block_background_fill": "#151b23",
        "block_label_background_fill": "transparent", "block_label_text_color": "#d7e0e9",
        "block_info_text_color": "#a1afbf", "border_color_primary": "#303a46",
        "border_color_accent": "#59edb4", "block_border_color": "#303a46",
        "input_background_fill": "#0f141b", "input_border_color": "#34404d",
        "input_placeholder_color": "#8795a7",
        "button_primary_background_fill": "#63edb4", "button_primary_text_color": "#06251c",
        "button_primary_background_fill_hover": "#8df7ca", "button_primary_border_color": "#63edb4",
        "button_secondary_background_fill": "#202934", "button_secondary_text_color": "#e5eef6",
        "button_secondary_background_fill_hover": "#2d3947", "button_secondary_border_color": "#364350",
    }
    return gr.themes.Base(primary_hue="emerald",neutral_hue="slate",font=["Segoe UI","Arial","sans-serif"]).set(
        **colors, **{k+"_dark":v for k,v in colors.items()})


HEADER = """
<header class="brandbar">
  <div class="brand"><svg aria-hidden="true" viewBox="0 0 40 40" width="40" height="40">
  <rect width="40" height="40" rx="12" fill="#64edb4"/>
  <path d="M8 18v5m6-11v17m6-22v26m6-19v12m6-9v6" stroke="#09271e" stroke-width="3.2" stroke-linecap="round"/>
  </svg><h1>Music<span>Splitter</span></h1></div>
  <div class="local"><i></i>Server lokal</div>
</header>"""


def heading(index, text):
    return gr.HTML(f'<div class="section-title"><span>0{index}</span><h2>{text}</h2></div>')


def illustration():
    bars = []
    for i in range(123):
        x = 12 + i*6
        h = 4 + (math.sin(i*.23)**2*74 + 19) * (.3 + .7*math.sin(i*2.19)**2)
        bars.append(f'<rect x="{x}" y="{115-h/2:.1f}" width="3" height="{h:.1f}" rx="1.5"/>')
    grooves = ''.join(f'<circle r="{r}" opacity="{.13+(r%5)*.045:.2f}"/>' for r in range(40,99,3))
    return f"""
    <div class="waiting">
    <svg aria-hidden="true" viewBox="0 0 756 230" width="100%">
      <defs>
        <linearGradient id="sound"><stop stop-color="#50ecc0" stop-opacity="0"/>
          <stop offset=".33" stop-color="#5cebb7"/><stop offset=".67" stop-color="#5cebb7"/>
          <stop offset="1" stop-color="#50ecc0" stop-opacity="0"/></linearGradient>
        <linearGradient id="disc" x1="0" y1="0" x2=".85" y2="1">
          <stop stop-color="#131b22"/><stop offset=".28" stop-color="#455361"/>
          <stop offset=".46" stop-color="#10161e"/><stop offset=".62" stop-color="#090e15"/>
          <stop offset=".82" stop-color="#33424d"/><stop offset="1" stop-color="#0c1016"/>
        </linearGradient>
        <linearGradient id="label" x2="1" y2="1"><stop stop-color="#adffdb"/>
          <stop offset="1" stop-color="#21c18b"/></linearGradient>
      </defs>
      <g fill="url(#sound)"><path d="M0 114H756V116H0z"/></g>
      <g fill="#56e6b5" opacity=".7">{''.join(bars)}</g>
      <g transform="translate(378 115) rotate(-24)">
        <circle r="104" fill="#0b1118" stroke="#455360" stroke-width="2"/>
        <circle r="99" fill="url(#disc)"/>
        <g fill="none" stroke="#8ca0af" stroke-width=".8">{grooves}</g>
        <path d="M-91 0A91 91 0 0 1 -64 -64M91 0A91 91 0 0 1 64 64" fill="none" stroke="#cadde6" opacity=".48"/>
        <circle r="37" fill="url(#label)"/><circle r="32" fill="none" stroke="#155741" opacity=".5"/>
        <path d="M-15 -18h30M-10 -14h20M-12 15h24M-7 19h14" stroke="#0c513c" stroke-width="2"/>
        <circle r="6" fill="#121a23" stroke="#defcef" stroke-width="2"/>
      </g>
    </svg>
    <h3>Belum ada lagu</h3>
    <p>Masukkan URL atau pilih file, lalu klik <b>Analisis audio</b>.<br>Daftar lagu dan pratinjau akan muncul di sini.</p>
    </div>"""
