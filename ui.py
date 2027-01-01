"""Antarmuka lokal MusicSplitter. Jalankan python ui.py."""
import os
os.environ["GRADIO_ANALYTICS_ENABLED"] = "False"
from functools import wraps
import gradio as gr
import config
from modules import editor, exporter

from pathlib import Path
import studio

CSS = Path(__file__).with_name("studio.css").read_text(encoding="utf-8")


def guarded(fn):
    @wraps(fn)
    def call(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except Exception as error:
            raise gr.Error(str(error) or "Operasi gagal. Periksa sumber audio.") from error
    return call


def details(session, n):
    if not session or not n or not 1 <= n <= len(session.result.tracks):
        return "Pilih baris lagu untuk melihat detail."
    t = session.result.tracks[int(n)-1]
    lines = [f"Lagu {int(n)}  ·  {exporter.timestamp(t.start)} – {exporter.timestamp(t.end)}"]
    c = t.correction
    if c:
        lines.append(f"Asli {c['original']:g} dtk  →  Saran {c['suggested']:g} dtk  ·  Skor {c['confidence']:.2f}  ·  {c['status']}")
        if c.get("preview") and c["status"] != "edited":
            lines.append(f"Dalam klip {c['original']-c['preview_start']:g} → {c['suggested']-c['preview_start']:g} dtk")
    info = t.identification or {}
    if info.get("candidate"):
        status = {"accepted":"Diterima", "rejected":"Ditolak", "edited":"Diedit manual",
                  "matched":"Judul cocok", "applied":"Diterapkan otomatis", "review":"Perlu ditinjau"}
        lines.append(f"AcoustID · {status.get(info.get('status'), 'Belum dipilih')}")
    return "\n".join(lines)


def refresh(s, number):
    valid = s and number and 1 <= number <= len(s.result.tracks)
    change = s.result.tracks[int(number)-1].correction if valid else None
    active = bool(change and change["status"] != "aligned")
    return details(s, number), gr.update(visible=active, interactive=active), gr.update(visible=active, interactive=active)


def selection_view(s, number):
    valid = s and number and 1 <= number <= len(s.result.tracks)
    track = s.result.tracks[int(number)-1] if valid else None
    hits = editor.candidates(track) if track else []
    options = [(f"{hit['title']} — {hit['artist']}  ·  {hit['score']:.3f}", f"{int(number)}:{i}")
               for i, hit in enumerate(hits)]
    info = (track.identification or {}) if track else {}
    selected = info.get("selected", 0 if info.get("status") in ("matched","applied") else None)
    value = options[selected][1] if isinstance(selected, int) and 0 <= selected < len(options) else None
    return (*refresh(s, number), gr.update(choices=options, value=value), gr.update(visible=bool(options)))


def view(s, n, clip=None):
    tracks = s.result.tracks
    pending = sum(bool(t.correction and t.correction["status"]=="pending") for t in tracks)
    reviews = sum((t.identification or {}).get("status") == "review" for t in tracks)
    summary = f"{s.result.name}\n{len(tracks)} lagu  ·  {reviews} judul perlu ditinjau  ·  {pending} usulan waktu"
    grid = gr.update(value=editor.rows(s.result))
    return s, grid, n, *selection_view(s, n), clip, summary, gr.update(value=None, visible=False)


@guarded
def analyze(old, url, file, listing, mode, identify, threshold, minimum, progress=gr.Progress()):
    s = editor.analyze(url, file, listing, mode, identify, threshold, minimum, progress)
    if listing and Path(listing).suffix.lower() == ".json":
        gr.Info("Sesi dipulihkan dalam folder baru.")
    editor.cleanup(old)
    for message in s.result.warnings[:4]:
        gr.Warning(message)
    return (*view(s, 1), gr.update(visible=False), gr.update(visible=True), gr.update(interactive=True))


def operation(action):
    @guarded
    def run(s, table, n, pos, choice):
        n = editor.edit(s, table, n, action, pos, choice)
        clip = editor.preview(s, n) if action == "Dengarkan" else None
        if action == "Simpan":
            gr.Info(f"Tersimpan di {s.metadata}")
        return view(s, n, clip)
    return run


@guarded
def render(s, table, n, fmt, bitrate, fade, padding, progress=gr.Progress()):
    progress(.01, desc="Memeriksa daftar lagu")
    editor.edit(s, table, n, "Simpan")
    out = exporter.export(s.source, s.metadata, fmt.lower(), int(bitrate), fade, padding, progress)
    gr.Info(f"Ekspor selesai di {out}")
    progress(1, desc="ZIP siap diunduh")
    return gr.update(value=str(out / "tracks.zip"), visible=True)


def select(s, evt: gr.SelectData):
    number = evt.index[0]+1
    return number, *selection_view(s, number), None


def build():
    with gr.Blocks(title="MusicSplitter", delete_cache=(3600, 86400)) as demo:
        state = gr.State(delete_callback=editor.cleanup)
        gr.HTML(studio.HEADER, container=False)
        with gr.Row(elem_id="workspace", equal_height=True):
            with gr.Column(scale=4, min_width=320, elem_id="source-panel"):
                studio.heading(1, "Sumber audio")
                url = gr.Textbox(label="URL YouTube", placeholder="https://youtu.be/…")
                gr.HTML('<div class="divider">atau</div>', container=False)
                file = gr.File(label="Pilih file audio atau video", type="filepath", height=112, show_label=False, elem_id="dropzone")
                mode = gr.Radio(["Otomatis","Deteksi audio","Hybrid"], value="Otomatis", label="Metode analisis", elem_id="method")
                identify = gr.Checkbox(label="Kenali lagu dengan AcoustID", value=False,
                                       info="Mengirim fingerprint dan durasi ke AcoustID.")
                with gr.Accordion("Sesi, tracklist & deteksi", open=False, elem_id="settings"):
                    listing = gr.File(label="Tracklist TXT/CSV atau sesi JSON", file_types=[".txt",".csv",".json"])
                    gr.Markdown("Untuk melanjutkan edit, pilih sumber yang sama dan metadata.json dari folder output. Sesi JSON melewati analisis ulang.")
                    threshold = gr.Slider(0.1, 1, value=.4, step=.01, label="Ambang deteksi")
                    minimum = gr.Slider(5, 300, value=60, step=5, label="Durasi minimum (detik)")
                    gr.Markdown("Otomatis mengutamakan chapter atau tracklist, lalu jeda berulang. Deteksi audio menampilkan juga perubahan musik tanpa jeda. Hybrid memerlukan chapter atau tracklist.")
                start = gr.Button("Analisis audio", variant="primary", elem_id="start")
                analysis_progress = gr.HTML("Hasil analisis akan muncul di editor.", elem_classes="job-progress")
            with gr.Column(scale=7, min_width=360, elem_id="editor-panel"):
                studio.heading(2, "Editor lagu")
                empty = gr.HTML(studio.illustration(), elem_id="empty", container=False)
                with gr.Column(visible=False, elem_id="tools") as tools:
                    status = gr.Textbox(lines=2, interactive=False, show_label=False, elem_id="status")
                    table = gr.Dataframe(headers=["Mulai","Judul","Artis"], type="array", datatype="str",
                                         row_count=1, show_row_numbers=True,
                                         interactive=True, max_height=290, show_label=False, buttons=[])
                    gr.Markdown("Klik baris untuk memilih lagu. Klik dua kali untuk mengedit sel.")
                    with gr.Row():
                        n = gr.Number(label="Nomor lagu", precision=0, minimum=1, value=1, min_width=90)
                        pos = gr.Textbox(label="Titik tambah / pisah", placeholder="00:03:15.500", min_width=150)
                    buttons = {}
                    with gr.Row():
                        for label in ["Tambah","Pisah","Gabung","Hapus","Simpan"]:
                            buttons[label] = gr.Button(label, min_width=75, elem_id="op-"+label)
                    detail = gr.Textbox(label="Detail lagu dan usulan", interactive=False, lines=2)
                    with gr.Column(visible=False, elem_id="identity") as identity:
                        choice = gr.Radio(choices=[], label="Pilih judul dan artis dari AcoustID", interactive=True)
                        with gr.Row():
                            buttons["Terima judul"] = gr.Button("Terima judul", variant="primary", min_width=115)
                            buttons["Tolak judul"] = gr.Button("Tolak usulan judul", min_width=135)
                    with gr.Row():
                        for label in ["Dengarkan","Terima","Tolak"]:
                            buttons[label] = gr.Button(label if label=="Dengarkan" else label+" waktu",
                                                       min_width=100, visible=label=="Dengarkan")
                    clip = gr.Audio(label="Pratinjau batas", interactive=False, buttons=[])
        with gr.Column(elem_id="export-panel"):
            studio.heading(3, "Ekspor")
            with gr.Row(elem_id="formats", equal_height=False):
                fmt = gr.Dropdown(["MP3","WAV","FLAC"], value="MP3", label="Format", min_width=115)
                bitrate = gr.Dropdown(list(exporter.BITRATES), value=192, label="MP3 (kbps)", min_width=115)
                fade = gr.Number(value=0, minimum=0, label="Fade (detik)", min_width=115)
                padding = gr.Number(value=0, minimum=0, label="Padding (detik)", min_width=115)
                save = gr.Button("Ekspor ZIP", variant="primary", interactive=False, min_width=150, elem_id="export")
            export_progress = gr.HTML("ZIP berisi semua lagu, metadata dan tracklist.", elem_classes="job-progress")
            archive = gr.File(label="Unduh hasil", interactive=False, visible=False)
        selection = [detail, buttons["Terima"], buttons["Tolak"], choice, identity]
        outputs = [state, table, n, *selection, clip, status, archive]
        jobs = dict(concurrency_id="audio", concurrency_limit=1, api_visibility="private")
        start.click(analyze, [state,url,file,listing,mode,identify,threshold,minimum], [*outputs,empty,tools,save],
                    show_progress_on=analysis_progress, **jobs)
        listing.change(lambda f: gr.update(value="Pulihkan sesi" if f and Path(f).suffix.lower()==".json"
                                           else "Analisis audio"), listing, start, queue=False)
        table.select(select, state, [n, *selection, clip], queue=False, show_progress="hidden")
        n.input(lambda: None, None, clip, queue=False)
        n.input(selection_view, [state,n], selection, queue=False, show_progress="hidden")
        for name, btn in buttons.items():
            btn.click(operation(name), [state,table,n,pos,choice], outputs, show_progress="hidden", **jobs)
        fmt.change(lambda x: gr.update(interactive=x=="MP3"), fmt, bitrate, queue=False)
        save.click(render, [state,table,n,fmt,bitrate,fade,padding], archive, show_progress_on=export_progress, **jobs)
    return demo


if __name__ == "__main__":
    build().queue().launch(server_name="127.0.0.1", share=False, footer_links=[],
                           blocked_paths=[str(config.BASE_DIR / ".env"), str(config.BASE_DIR / "database")],
                           theme=studio.theme(),
                           css=CSS)
