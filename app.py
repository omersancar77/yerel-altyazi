"""Yerel Altyazı: çevrimdışı Türkçe metin ve altyazı."""
import argparse
from dataclasses import dataclass
import math
from pathlib import Path
import queue
import sys
import threading


@dataclass(frozen=True)
class Cue:
    start_ms: int
    end_ms: int
    text: str


def cues_from_segments(segments):
    for segment in segments:
        text = ' '.join(segment.text.split())
        if not text:
            continue
        if not all(math.isfinite(value) for value in (segment.start, segment.end)):
            continue
        start = max(0, round(segment.start * 1000))
        yield Cue(start, max(start + 1, round(segment.end * 1000)), text)


def timecode(ms):
    seconds, millis = divmod(ms, 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f'{hours:02}:{minutes:02}:{seconds:02},{millis:03}'


def save_outputs(cues, directory, stem):
    if not cues:
        raise ValueError('Anlaşılır konuşma bulunamadı. Çıktı oluşturulmadı.')
    txt = '\n'.join(cue.text for cue in cues) + '\n'
    srt = '\n'.join(
        f'{i}\n{timecode(cue.start_ms)} --> {timecode(cue.end_ms)}\n{cue.text}\n'
        for i, cue in enumerate(cues, 1)
    ) + '\n'
    for attempt in range(1, 10000):
        name = stem if attempt == 1 else f'{stem} ({attempt})'
        paths = tuple(directory / f'{name}.{ext}' for ext in ('txt', 'srt'))
        created = []
        try:
            for path, content in zip(paths, (txt, srt)):
                with path.open('x', encoding='utf-8', newline='\n') as stream:
                    created.append(path)
                    stream.write(content)
            return paths
        except BaseException as error:
            for path in created:
                path.unlink(missing_ok=True)
            if not isinstance(error, FileExistsError):
                raise
    raise OSError('Boş bir çıktı adı bulunamadı.')


def _model(name, offline, status):
    try:
        from faster_whisper import WhisperModel
        from faster_whisper.utils import download_model
        from huggingface_hub.errors import LocalEntryNotFoundError
        import onnxruntime
    except ImportError as exc:
        raise RuntimeError('Whisper kurulmamış. Önce Baslat.cmd dosyasını çalıştırın.') from exc
    onnxruntime.disable_telemetry_events()
    status('Whisper modeli yükleniyor…')
    spec = {'device': 'cpu', 'compute_type': 'int8'}
    try:
        cached = Path(download_model(name, local_files_only=True))
    except LocalEntryNotFoundError:
        cached = None
    required = ('config.json', 'model.bin', 'tokenizer.json')
    if cached is None or not all((cached / file).is_file() for file in required):
        if offline:
            raise RuntimeError('Model çevrimdışı önbellekte yok veya eksik. İlk indirme için internet bağlantısı gerekiyor.')
        status('Whisper modeli indiriliyor. Ses veya video dosyanız gönderilmez.')
        cached = Path(download_model(name))
    if not all((cached / file).is_file() for file in required):
        raise RuntimeError('Whisper modeli eksik indirildi. Bağlantınızı kontrol edip yeniden deneyin.')
    return WhisperModel(str(cached), **spec)


def transcribe(source, output_dir, model_name='base', offline=False,
               status=lambda _: None):
    if not source.is_file():
        raise FileNotFoundError('Ses veya video dosyası bulunamadı.')
    if not output_dir.is_dir():
        raise NotADirectoryError('Geçerli bir kayıt klasörü seçin.')
    model = _model(model_name, offline, status)
    status('Türkçe konuşma çözümleniyor…')
    segments, _ = model.transcribe(str(source), language='tr', task='transcribe',
                                   beam_size=5, vad_filter=True)
    cues = list(cues_from_segments(segments))
    status('TXT ve SRT kaydediliyor…')
    return save_outputs(cues, output_dir, source.stem)


def gui():
    try:
        import tkinter as tk
        from tkinter import filedialog, messagebox, ttk
        root = tk.Tk()
    except (ImportError, RuntimeError) as exc:
        print(f'Arayüz açılamadı: {exc}', file=sys.stderr)
        return 1
    except Exception as exc:
        print(f'Arayüz açılamadı: {exc}', file=sys.stderr)
        return 1

    root.title('Yerel Altyazı')
    root.minsize(565, 250)
    root.columnconfigure(0, weight=1)
    pane = ttk.Frame(root, padding=20)
    pane.grid(sticky='nsew')
    pane.columnconfigure(1, weight=1)
    source = tk.StringVar()
    destination = tk.StringVar()
    offline = tk.BooleanVar()
    status = tk.StringVar(value='Bir ses veya video dosyası seçin.')
    messages = queue.Queue()
    busy = False
    controls = []

    def pick_input():
        path = filedialog.askopenfilename(
            parent=root, title='Ses veya video seç',
            filetypes=[
                ('Ses ve video', '*.wav *.mp3 *.m4a *.ogg *.flac *.aac *.opus *.mp4 *.mkv *.mov *.webm *.avi *.m4v'),
                ('Tüm dosyalar', '*.*')
            ],
        )
        if path:
            source.set(path)
            destination.set(str(Path(path).parent))

    def pick_output():
        path = filedialog.askdirectory(
            parent=root, title='Kayıt klasörü seç',
            initialdir=destination.get() or str(Path.home())
        )
        if path:
            destination.set(path)

    def set_busy(value):
        nonlocal busy
        busy = value
        for widget in controls:
            widget.configure(state='disabled' if value else 'normal')
        if value:
            progress.start(12)
        else:
            progress.stop()

    def work(file, folder, local_only):
        try:
            result = transcribe(file, folder, offline=local_only,
                                status=lambda msg: messages.put(('status', msg)))
        except Exception as exc:
            messages.put(('error', str(exc) or type(exc).__name__))
        else:
            messages.put(('success', result))

    def start():
        if not source.get() or not destination.get():
            messagebox.showwarning('Dosya ve klasör seçin',
                                   'Önce giriş dosyasını ve kayıt klasörünü seçin.', parent=root)
            return
        set_busy(True)
        threading.Thread(target=work, daemon=True, args=(
            Path(source.get()), Path(destination.get()), offline.get()
        )).start()

    def poll():
        while True:
            try:
                kind, value = messages.get_nowait()
            except queue.Empty:
                break
            if kind == 'status':
                status.set(value)
            else:
                set_busy(False)
                if kind == 'success':
                    status.set('Tamamlandı: TXT ve SRT kaydedildi.')
                    messagebox.showinfo('Dosyalar hazır', '\n'.join(map(str, value)), parent=root)
                else:
                    status.set('İşlem tamamlanamadı.')
                    messagebox.showerror('Yerel Altyazı', value, parent=root)
        root.after(100, poll)

    def close():
        if not busy or messagebox.askokcancel(
                'Yerel Altyazı', 'İşlem sürüyor. Yine de kapatılsın mı?', parent=root):
            root.destroy()

    ttk.Label(pane, text='Türkçe ses ve videodan TXT ve SRT', font=('TkDefaultFont', 14, 'bold')).grid(
        row=0, column=0, columnspan=3, sticky='w', pady=(0, 15))
    for row, label, value, action in (
        (1, 'Giriş dosyası', source, pick_input), (2, 'Kayıt klasörü', destination, pick_output)
    ):
        ttk.Label(pane, text=label).grid(row=row, column=0, sticky='w', padx=(0, 8))
        ttk.Entry(pane, textvariable=value, state='readonly').grid(
            row=row, column=1, sticky='ew', pady=4, padx=(0, 8))
        button = ttk.Button(pane, text='Seç…', command=action)
        button.grid(row=row, column=2, sticky='ew', pady=4)
        controls.append(button)
    check = ttk.Checkbutton(pane, text='Çevrimdışı (model daha önce indirilmiş olmalı)', variable=offline)
    check.grid(row=3, columnspan=3, sticky='w', pady=8)
    button = ttk.Button(pane, text='Yazıya çevir', command=start)
    button.grid(row=4, columnspan=3, sticky='ew')
    controls.extend([check, button])
    progress = ttk.Progressbar(pane, mode='indeterminate')
    progress.grid(row=5, columnspan=3, sticky='ew', pady=8)
    ttk.Label(pane, textvariable=status, wraplength=500).grid(row=6, columnspan=3, sticky='w')
    root.protocol('WM_DELETE_WINDOW', close)
    root.after(100, poll)
    root.mainloop()
    return 0


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        return gui()
    parser = argparse.ArgumentParser(description='Türkçe ses/video dosyasından yerel olarak TXT ve SRT üretir.')
    parser.add_argument('input', type=Path, help='Ses veya video dosyası')
    parser.add_argument('--output-dir', type=Path, help='Çıktı klasörü (varsayılan: girişin klasörü)')
    parser.add_argument('--model', default='base', choices=['tiny', 'base', 'small', 'medium', 'large-v3', 'turbo'])
    parser.add_argument('--offline', action='store_true', help='Yalnızca daha önce indirilmiş modeli kullan')
    opts = parser.parse_args(args)
    try:
        paths = transcribe(opts.input, opts.output_dir or opts.input.parent, opts.model,
                           opts.offline, lambda msg: print(msg, file=sys.stderr))
    except Exception as exc:
        print(f'Hata: {exc}', file=sys.stderr)
        return 1
    for path in paths:
        print(path)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
