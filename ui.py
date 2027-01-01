"""Local MusicSplitter interface. Run python ui.py."""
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
            raise gr.Error(str(error) or "Operation failed. Check the audio source.") from error
    return call


def details(session, n):
    if not session or not n or not 1 <= n <= len(session.result.tracks):
        return "Select a track to see its details."
    t = session.result.tracks[int(n)-1]
    lines = [f"Track {int(n)}  ·  {exporter.timestamp(t.start)} – {exporter.timestamp(t.end)}"]
    c = t.correction
    if c:
        lines.append(f"Original {c['original']:g} s  →  Suggested {c['suggested']:g} s  ·  Score {c['confidence']:.2f}  ·  {c['status']}")
        if c.get("preview") and c["status"] != "edited":
            lines.append(f"In preview {c['original']-c['preview_start']:g} → {c['suggested']-c['preview_start']:g} s")
    info = t.identification or {}
    if info.get("candidate"):
        status = {"accepted":"Accepted", "rejected":"Rejected", "edited":"Edited manually",
                  "matched":"Title matched", "applied":"Applied automatically", "review":"Needs review"}
        lines.append(f"AcoustID · {status.get(info.get('status'), 'No selection')}")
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
    summary = f"{s.result.name}\nTracks: {len(tracks)}  ·  Titles to review: {reviews}  ·  Timing suggestions: {pending}"
    grid = gr.update(value=editor.rows(s.result))
    return s, grid, n, *selection_view(s, n), clip, summary, gr.update(value=None, visible=False)


@guarded
def analyze(old, url, file, listing, mode, identify, threshold, minimum, progress=gr.Progress()):
    s = editor.analyze(url, file, listing, mode, identify, threshold, minimum, progress)
    if listing and Path(listing).suffix.lower() == ".json":
        gr.Info("Session restored in a new folder.")
    editor.cleanup(old)
    for message in s.result.warnings[:4]:
        gr.Warning(message)
    return (*view(s, 1), gr.update(visible=False), gr.update(visible=True), gr.update(interactive=True))


def operation(action):
    @guarded
    def run(s, table, n, pos, choice):
        n = editor.edit(s, table, n, action, pos, choice)
        clip = editor.preview(s, n) if action == "Preview" else None
        if action == "Save":
            gr.Info(f"Saved to {s.metadata}")
        return view(s, n, clip)
    return run


@guarded
def render(s, table, n, fmt, bitrate, fade, padding, progress=gr.Progress()):
    progress(.01, desc="Checking tracklist")
    editor.edit(s, table, n, "Save")
    out = exporter.export(s.source, s.metadata, fmt.lower(), int(bitrate), fade, padding, progress)
    gr.Info(f"Exported to {out}")
    progress(1, desc="ZIP ready for download")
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
                studio.heading(1, "Audio source")
                url = gr.Textbox(label="YouTube URL", placeholder="https://youtu.be/…")
                gr.HTML('<div class="divider">or</div>', container=False)
                file = gr.File(label="Choose an audio or video file", type="filepath", height=112, show_label=False, elem_id="dropzone")
                mode = gr.Radio(["Automatic","Audio only","Hybrid"], value="Automatic", label="Analysis mode", elem_id="method")
                identify = gr.Checkbox(label="Identify tracks with AcoustID", value=False,
                                       info="Sends fingerprints and track durations to AcoustID.")
                with gr.Accordion("Session, tracklist & detection", open=False, elem_id="settings"):
                    listing = gr.File(label="Tracklist (TXT/CSV) or session (JSON)", file_types=[".txt",".csv",".json"])
                    gr.Markdown("To resume without analyzing again, select the same source and load metadata.json from the output folder.")
                    threshold = gr.Slider(0.1, 1, value=.4, step=.01, label="Detection threshold")
                    minimum = gr.Slider(5, 300, value=60, step=5, label="Minimum track length (seconds)")
                    gr.Markdown("Automatic uses chapters or a tracklist first, then looks for recurring pauses. Audio only also detects changes without pauses. Hybrid requires chapters or a tracklist.")
                start = gr.Button("Analyze audio", variant="primary", elem_id="start")
                analysis_progress = gr.HTML("Analysis results will appear in the editor.", elem_classes="job-progress")
            with gr.Column(scale=7, min_width=360, elem_id="editor-panel"):
                studio.heading(2, "Track editor")
                empty = gr.HTML(studio.illustration(), elem_id="empty", container=False)
                with gr.Column(visible=False, elem_id="tools") as tools:
                    status = gr.Textbox(lines=2, interactive=False, show_label=False, elem_id="status")
                    table = gr.Dataframe(headers=["Start","Title","Artist"], type="array", datatype="str",
                                         row_count=1, show_row_numbers=True,
                                         interactive=True, max_height=290, show_label=False, buttons=[])
                    gr.Markdown("Click a row to select a track. Double-click a cell to edit it.")
                    with gr.Row():
                        n = gr.Number(label="Track number", precision=0, minimum=1, value=1, min_width=90)
                        pos = gr.Textbox(label="Add or split at", placeholder="00:03:15.500", min_width=150)
                    buttons = {}
                    with gr.Row():
                        for label in ["Add","Split","Merge","Delete","Save"]:
                            buttons[label] = gr.Button(label, min_width=75, elem_id="op-"+label)
                    detail = gr.Textbox(label="Track details and suggestions", interactive=False, lines=2)
                    with gr.Column(visible=False, elem_id="identity") as identity:
                        choice = gr.Radio(choices=[], label="Choose a title and artist from AcoustID", interactive=True)
                        with gr.Row():
                            buttons["Accept title"] = gr.Button("Accept title", variant="primary", min_width=115)
                            buttons["Reject title"] = gr.Button("Reject title", min_width=135)
                    with gr.Row():
                        for label in ["Preview","Accept","Reject"]:
                            buttons[label] = gr.Button(label if label=="Preview" else label+" time",
                                                       min_width=100, visible=label=="Preview")
                    clip = gr.Audio(label="Boundary preview", interactive=False, buttons=[])
        with gr.Column(elem_id="export-panel"):
            studio.heading(3, "Export")
            with gr.Row(elem_id="formats", equal_height=False):
                fmt = gr.Dropdown(["MP3","WAV","FLAC"], value="MP3", label="Format", min_width=115)
                bitrate = gr.Dropdown(list(exporter.BITRATES), value=192, label="MP3 (kbps)", min_width=115)
                fade = gr.Number(value=0, minimum=0, label="Fade (seconds)", min_width=115)
                padding = gr.Number(value=0, minimum=0, label="Padding (seconds)", min_width=115)
                save = gr.Button("Export ZIP", variant="primary", interactive=False, min_width=150, elem_id="export")
            export_progress = gr.HTML("The ZIP includes all tracks, metadata and the tracklist.", elem_classes="job-progress")
            archive = gr.File(label="Download ZIP", interactive=False, visible=False)
        selection = [detail, buttons["Accept"], buttons["Reject"], choice, identity]
        outputs = [state, table, n, *selection, clip, status, archive]
        jobs = dict(concurrency_id="audio", concurrency_limit=1, api_visibility="private")
        start.click(analyze, [state,url,file,listing,mode,identify,threshold,minimum], [*outputs,empty,tools,save],
                    show_progress_on=analysis_progress, **jobs)
        listing.change(lambda f: gr.update(value="Restore session" if f and Path(f).suffix.lower()==".json"
                                           else "Analyze audio"), listing, start, queue=False)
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
