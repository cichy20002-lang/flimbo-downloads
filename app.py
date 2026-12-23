import os
import re
import sys
import queue
import shutil
import threading
import subprocess
import json
import urllib.request
import urllib.parse
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urlparse
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import yt_dlp
import imageio_ffmpeg

APP_NAME = "FLIMBO UNIVERSAL DOWNLOADER"
DEFAULT_OUTPUT = str(Path.home() / "Videos" / "FLIMBO")

def safe_name(value):
    value = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", str(value or "Materiał"))
    return value.strip(" .")[:160] or "Materiał"

class QueueLogger:
    def __init__(self, events, item_id):
        self.events, self.item_id = events, item_id
    def debug(self, msg):
        # Intentionally omit verbose destination messages to keep local logs minimal.
        pass
    def warning(self, msg):
        self.events.put(("log", f"[{self.item_id}] UWAGA: {msg}"))
    def error(self, msg):
        self.events.put(("log", f"[{self.item_id}] BŁĄD: {msg}"))

class DownloaderApp:
    def __init__(self, root):
        self.root = root
        root.title(APP_NAME)
        root.geometry("1120x780")
        root.minsize(900, 650)
        root.configure(bg="#101820")
        try:
            icon_path = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / "flimbo.ico"
            if icon_path.exists(): root.iconbitmap(str(icon_path))
        except Exception:
            pass
        self.events = queue.Queue()
        self.stop_event = threading.Event()
        self.running = False
        self.items = {}
        self.item_counter = 0
        self.output_dir = tk.StringVar(value=DEFAULT_OUTPUT)
        self.workers = tk.IntVar(value=5)
        self.quality = tk.StringVar(value="Najlepsza dostępna")
        self.status_text = tk.StringVar(value="Gotowy. Wklej linki do obsługiwanych serwisów wideo.")
        self._build_ui()
        root.after(150, self._poll_events)
        root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self):
        style = ttk.Style()
        try: style.theme_use("clam")
        except tk.TclError: pass
        style.configure(".", background="#101820", foreground="#E8F1F5", font=("Segoe UI", 9))
        style.configure("TFrame", background="#101820")
        style.configure("TLabelframe", background="#17232D", foreground="#39D6C5", bordercolor="#304653")
        style.configure("TLabelframe.Label", background="#17232D", foreground="#39D6C5", font=("Segoe UI", 9, "bold"))
        style.configure("TLabel", background="#101820", foreground="#DCE7EC")
        style.configure("Title.TLabel", background="#101820", foreground="#48E0CF", font=("Segoe UI", 22, "bold"))
        style.configure("Sub.TLabel", background="#101820", foreground="#9DB2BC", font=("Segoe UI", 9))
        style.configure("TButton", background="#263946", foreground="#F2F7F9", bordercolor="#3B5664", padding=(10, 7))
        style.map("TButton", background=[("active", "#355364"), ("disabled", "#202B32")], foreground=[("disabled", "#71818A")])
        style.configure("Accent.TButton", background="#087F79", foreground="#FFFFFF", font=("Segoe UI", 10, "bold"), padding=(14, 9))
        style.map("Accent.TButton", background=[("active", "#0AA69A")])
        style.configure("TEntry", fieldbackground="#0D151C", foreground="#E8F1F5", insertcolor="#E8F1F5")
        style.configure("TCombobox", fieldbackground="#0D151C", background="#263946", foreground="#E8F1F5", arrowcolor="#48E0CF")
        style.map("TCombobox", fieldbackground=[("readonly", "#0D151C")], foreground=[("readonly", "#E8F1F5")])
        style.configure("Treeview", rowheight=30, font=("Segoe UI", 9), background="#15212A", fieldbackground="#15212A", foreground="#E8F1F5")
        style.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"), background="#263946", foreground="#48E0CF")
        style.map("Treeview", background=[("selected", "#075E5B")], foreground=[("selected", "#FFFFFF")])
        style.configure("Horizontal.TProgressbar", troughcolor="#263946", background="#39D6C5")
        outer = ttk.Frame(self.root, padding=18)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="FLIMBO UNIVERSAL DOWNLOADER", style="Title.TLabel").pack(anchor="w")
        ttk.Label(outer, text="JEDNA KOLEJKA • WIELE SERWISÓW • PEŁNA KONTROLA POBIERANIA", style="Sub.TLabel").pack(anchor="w", pady=(3, 14))
        top = ttk.LabelFrame(outer, text="Wklej linki do materiałów — jeden adres w każdym wierszu", padding=10)
        top.pack(fill="x")
        self.links = tk.Text(top, height=5, wrap="word", font=("Segoe UI", 9), bg="#0D151C", fg="#E8F1F5", insertbackground="#48E0CF", relief="flat", padx=8, pady=7)
        self.links.pack(fill="x", expand=True)
        row = ttk.Frame(top); row.pack(fill="x", pady=(7, 0))
        ttk.Button(row, text="Dodaj do kolejki", command=self.add_links).pack(side="left")
        ttk.Button(row, text="Wyczyść pole", command=lambda: self.links.delete("1.0", "end")).pack(side="left", padx=6)
        settings = ttk.LabelFrame(outer, text="Ustawienia", padding=9)
        settings.pack(fill="x", pady=10)
        ttk.Label(settings, text="Folder zapisu:").grid(row=0, column=0, sticky="w")
        ttk.Entry(settings, textvariable=self.output_dir).grid(row=0, column=1, sticky="ew", padx=7)
        ttk.Button(settings, text="Przeglądaj…", command=self.choose_folder).grid(row=0, column=2)
        ttk.Label(settings, text="Jednoczesne pobrania:").grid(row=1, column=0, sticky="w", pady=(8, 0))
        ttk.Spinbox(settings, from_=1, to=15, width=5, textvariable=self.workers).grid(row=1, column=1, sticky="w", padx=7, pady=(8, 0))
        ttk.Label(settings, text="Jakość:").grid(row=1, column=2, sticky="e", pady=(8, 0), padx=(8, 4))
        ttk.Combobox(settings, textvariable=self.quality, state="readonly", width=22,
                     values=("Najlepsza dostępna", "Do 1080p", "Do 720p", "Do 480p")).grid(row=1, column=3, sticky="w", pady=(8, 0))
        settings.columnconfigure(1, weight=1)
        actions = ttk.Frame(outer); actions.pack(fill="x", pady=(0, 8))
        self.start_btn = ttk.Button(actions, text="▶  START POBIERANIA", style="Accent.TButton", command=self.start_downloads)
        self.start_btn.pack(side="left")
        self.stop_btn = ttk.Button(actions, text="■  ZATRZYMAJ KOLEJKĘ", command=self.stop_downloads, state="disabled")
        self.stop_btn.pack(side="left", padx=7)
        ttk.Button(actions, text="Wybierz sezon / odcinki", command=self.choose_series).pack(side="left", padx=7)
        ttk.Button(actions, text="Usuń zaznaczone", command=self.remove_selected).pack(side="left")
        ttk.Button(actions, text="Otwórz folder", command=self.open_folder).pack(side="right")
        table_frame = ttk.Frame(outer); table_frame.pack(fill="both", expand=True)
        cols = ("title", "state", "progress", "size")
        self.table = ttk.Treeview(table_frame, columns=cols, show="headings", selectmode="extended")
        for col, label in zip(cols, ("Materiał", "Status", "Postęp", "Pobrano")): self.table.heading(col, text=label)
        self.table.column("title", width=520, anchor="w")
        self.table.column("state", width=145, anchor="center")
        self.table.column("progress", width=100, anchor="center")
        self.table.column("size", width=100, anchor="e")
        scroll = ttk.Scrollbar(table_frame, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=scroll.set)
        self.table.pack(side="left", fill="both", expand=True); scroll.pack(side="right", fill="y")
        self.progress = ttk.Progressbar(outer, mode="indeterminate")
        self.progress.pack(fill="x", pady=(9, 3))
        ttk.Label(outer, textvariable=self.status_text).pack(anchor="w")
        log_frame = ttk.LabelFrame(outer, text="Komunikaty", padding=6)
        log_frame.pack(fill="x", pady=(8, 0))
        self.log = tk.Text(log_frame, height=5, state="disabled", wrap="word", font=("Consolas", 8), bg="#0D151C", fg="#A9C0CA", insertbackground="#48E0CF", relief="flat", padx=7, pady=6)
        self.log.pack(fill="x")

    def choose_folder(self):
        folder = filedialog.askdirectory(initialdir=self.output_dir.get() or str(Path.home()))
        if folder: self.output_dir.set(folder)

    def add_links(self):
        raw = self.links.get("1.0", "end").strip()
        urls = list(dict.fromkeys(x.strip() for x in raw.splitlines() if x.strip()))
        added = 0
        for url in urls:
            parsed = urlparse(url)
            if parsed.scheme not in ("https", "http") or not parsed.hostname or parsed.username or parsed.password:
                self._log("Pominięto nieprawidłowy adres. Wymagany jest publiczny link http/https.")
                continue
            if "." not in parsed.hostname or parsed.hostname in ("localhost", "127.0.0.1"):
                self._log("Pominięto adres, który nie wygląda na publiczną stronę internetową.")
                continue
            self.item_counter += 1
            iid = str(self.item_counter)
            title = (parsed.hostname or "Materiał") + " — " + (url.rstrip("/").split("/")[-1] or "strona główna")
            self.items[iid] = {"url": url, "title": title, "status": "Oczekuje"}
            self.table.insert("", "end", iid=iid, values=(title, "Oczekuje", "—", "—"))
            added += 1
        self.status_text.set(f"Dodano {added} linków do kolejki. Serwis zostanie rozpoznany podczas analizy.")

    def choose_series(self):
        selected = self.table.selection()
        if not selected:
            messagebox.showinfo("Wybór sezonu", "Zaznacz najpierw link serialu w kolejce.")
            return
        iid = selected[0]
        item = self.items.get(iid)
        if not item:
            messagebox.showinfo("Wybór sezonu", "Zaznacz główny link serialu, a nie odcinek.")
            return
        match = re.search(r"-odcinki,(\d+)", item["url"])
        if not match:
            messagebox.showinfo("Wybór sezonu", "Ten adres nie wygląda na stronę serialu TVP VOD. Wklej link całego serialu, np. adres kończący się na -odcinki,392631.")
            return
        win = tk.Toplevel(self.root)
        win.title("FLIMBO TVP Downloader — wybór sezonu")
        win.geometry("620x480")
        win.transient(self.root)
        win.grab_set()
        frame = ttk.Frame(win, padding=14); frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Pobieranie listy sezonów i odcinków…", font=("Segoe UI", 11, "bold")).pack(anchor="w")
        ttk.Label(frame, text="To może chwilę potrwać. Program pobiera spis bez rozpoczynania pobierania filmów.").pack(anchor="w", pady=(5, 10))
        self.series_picker_window = win
        self.series_picker_frame = frame
        self.series_picker_data = None
        self.series_picker_iid = iid
        threading.Thread(target=self._fetch_series_data, args=(iid, item["url"], match.group(1)), daemon=True).start()

    def _tvp_api_get(self, endpoint):
        url = "https://vod.tvp.pl/api/products/" + endpoint.lstrip("/")
        request = urllib.request.Request(url, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) FLIMBO-TVp-Downloader",
            "Accept": "application/json",
        })
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))

    def _fetch_series_data(self, iid, series_url, series_id):
        try:
            metadata = self._tvp_api_get(f"vods/serials/{series_id}?lang=pl&platform=BROWSER")
            seasons = self._tvp_api_get(f"vods/serials/{series_id}/seasons?lang=pl&platform=BROWSER")
            if isinstance(seasons, dict):
                seasons = seasons.get("items") or seasons.get("seasons") or seasons.get("data") or []
            if not isinstance(seasons, list) or not seasons:
                raise RuntimeError("TVP nie zwróciło listy sezonów dla tego serialu.")
            result = []
            for index, season in enumerate(seasons, 1):
                season_id = season.get("id")
                if not season_id:
                    continue
                episodes = self._tvp_api_get(
                    f"vods/serials/{series_id}/seasons/{season_id}/episodes?lang=pl&platform=BROWSER")
                if isinstance(episodes, dict):
                    episodes = episodes.get("items") or episodes.get("episodes") or episodes.get("data") or []
                clean = []
                for episode in episodes if isinstance(episodes, list) else []:
                    if not isinstance(episode, dict):
                        continue
                    url = episode.get("webUrl") or episode.get("url")
                    title = episode.get("title") or episode.get("subtitle") or f"Odcinek {episode.get('number') or ''}".strip()
                    if url and str(url).startswith(("https://vod.tvp.pl/", "http://vod.tvp.pl/")):
                        clean.append({"url": url, "title": title})
                season_label = season.get("title") or f"Sezon {index}"
                # Zachowujemy osobny identyfikator i numer sezonu. Nie używamy
                # samego tytułu jako klucza, bo TVP może zwrócić powtarzające się nazwy.
                result.append({
                    "id": str(season_id),
                    "number": index,
                    "title": season_label,
                    "label": season_label if "sezon" in season_label.lower() else f"Sezon {index} — {season_label}",
                    "episodes": clean,
                })
            if not any(s["episodes"] for s in result):
                raise RuntimeError("TVP zwróciło sezony, ale nie udostępniło adresów odcinków.")
            self.events.put(("series_loaded", iid, metadata.get("title") or self.items[iid]["title"], result))
        except Exception as exc:
            self.events.put(("series_error", f"Nie udało się pobrać listy sezonów.\n{type(exc).__name__}: {exc}"))

    def _show_series_picker(self, series_title, seasons):
        win = getattr(self, "series_picker_window", None)
        if not win or not win.winfo_exists():
            return
        for child in self.series_picker_frame.winfo_children():
            child.destroy()
        frame = self.series_picker_frame
        ttk.Label(frame, text=series_title, font=("Segoe UI", 12, "bold")).pack(anchor="w", pady=(0, 8))
        ttk.Label(frame, text="Wybierz sezon:").pack(anchor="w")
        names = [s.get("label") or s.get("title") or f"Sezon {i+1}" for i, s in enumerate(seasons)]
        season_var = tk.StringVar(value=names[0])
        combo = ttk.Combobox(frame, textvariable=season_var, values=names, state="readonly")
        combo.pack(fill="x", pady=(3, 8))
        ttk.Label(frame, text="Odcinki (możesz zaznaczyć kilka przytrzymując Ctrl lub Shift):").pack(anchor="w")
        list_frame = ttk.Frame(frame); list_frame.pack(fill="both", expand=True, pady=(4, 8))
        episode_list = tk.Listbox(list_frame, selectmode="extended", exportselection=False,
                                  font=("Segoe UI", 9), height=14)
        scroll = ttk.Scrollbar(list_frame, orient="vertical", command=episode_list.yview)
        episode_list.configure(yscrollcommand=scroll.set)
        episode_list.pack(side="left", fill="both", expand=True); scroll.pack(side="right", fill="y")
        self.series_picker_data = seasons
        self.series_picker_list = episode_list
        self.series_picker_combo = combo
        def refresh(*_):
            episode_list.delete(0, "end")
            # Używamy indeksu wybranego w comboboxie, nigdy porównania tytułów.
            # Dzięki temu powtarzające się nazwy sezonów nie kierują do sezonu 1.
            selected_index = combo.current()
            if selected_index < 0 or selected_index >= len(seasons):
                selected_index = 0
            season = seasons[selected_index]
            for ep in season["episodes"]:
                episode_list.insert("end", ep["title"])
            # Celowo nie zaznaczamy automatycznie wszystkich odcinków.
            # Użytkownik sam wybiera odcinki lub używa „Dodaj cały sezon”.
        combo.bind("<<ComboboxSelected>>", refresh)
        refresh()
        buttons = ttk.Frame(frame); buttons.pack(fill="x")
        ttk.Button(buttons, text="Zaznacz wszystkie", command=lambda: episode_list.selection_set(0, "end")).pack(side="left")
        ttk.Button(buttons, text="Dodaj wybrane", command=lambda: self._queue_series_episodes(False)).pack(side="right")
        ttk.Button(buttons, text="Dodaj cały sezon", command=lambda: self._queue_series_episodes(True)).pack(side="right", padx=7)

    def _queue_series_episodes(self, all_episodes):
        if not self.series_picker_data:
            return
        # Pobieramy dokładnie sezon wskazany po indeksie w comboboxie.
        season_index = self.series_picker_combo.current()
        if season_index < 0 or season_index >= len(self.series_picker_data):
            season_index = 0
        season = self.series_picker_data[season_index]
        indexes = range(len(season["episodes"])) if all_episodes else self.series_picker_list.curselection()
        chosen = [season["episodes"][i] for i in indexes]
        if not chosen:
            messagebox.showinfo("Wybór odcinków", "Zaznacz przynajmniej jeden odcinek.")
            return
        existing = {x["url"] for x in self.items.values()}
        added = 0
        for episode in chosen:
            if episode["url"] in existing:
                continue
            self.item_counter += 1
            iid = str(self.item_counter)
            season_label = season.get("label") or season.get("title") or f"Sezon {season_index + 1}"
            self.items[iid] = {
                "url": episode["url"],
                "title": episode["title"],
                "status": "Oczekuje",
                "single_video": True,
                "season_label": season_label,
            }
            self.table.insert("", "end", iid=iid, values=(f"{season_label} — {episode['title']}", "Oczekuje", "—", "—"))
            existing.add(episode["url"])
            added += 1
        self.status_text.set(f"Dodano {added} odcinków do kolejki.")
        if getattr(self, "series_picker_window", None):
            self.series_picker_window.destroy()

    def start_downloads(self):
        if self.running: return
        pending = [i for i, x in self.items.items() if x["status"] in ("Oczekuje", "Błąd", "Przerwano")]
        if not pending:
            messagebox.showinfo("Kolejka", "Najpierw dodaj linki do kolejki."); return
        try: workers = max(1, min(15, int(self.workers.get())))
        except Exception:
            messagebox.showerror("Ustawienia", "Liczba pobrań musi wynosić od 1 do 15."); return
        out = self.output_dir.get().strip()
        if not out:
            messagebox.showerror("Folder", "Wybierz folder zapisu."); return
        Path(out).mkdir(parents=True, exist_ok=True)
        self.stop_event.clear()
        self.running = True
        self.start_btn.configure(state="disabled"); self.stop_btn.configure(state="normal")
        self.progress.start(12)
        threading.Thread(target=self._run_batch, args=(pending, out, workers, self.quality.get()), daemon=True).start()

    def _extract_info(self, url):
        opts = {"quiet": True, "no_warnings": False, "skip_download": True,
                "ignoreerrors": False, "noplaylist": False, "logger": QueueLogger(self.events, "FLIMBO"),
                "socket_timeout": 30}
        with yt_dlp.YoutubeDL(opts) as ydl:
            return ydl.extract_info(url, download=False)

    def _run_batch(self, pending, output_dir, max_workers, quality):
        expanded = []
        try:
            for iid in pending:
                if self.stop_event.is_set(): break
                item = self.items[iid]
                self.events.put(("state", iid, "Analizowanie…", "—", "—"))
                try:
                    info = self._extract_info(item["url"])
                    # Linki dodane z selektora sezonów TVP są pojedynczymi odcinkami.
                    # Nie rozwijamy ich ponownie do playlisty całego serialu/sezonu.
                    entries = [] if item.get("single_video") else (
                        [e for e in (info.get("entries") or []) if e]
                        if info.get("_type") == "playlist" or info.get("entries") is not None else []
                    )
                    if entries:
                        self.events.put(("log", f"Wykryto listę: {info.get('title') or 'TVP VOD'} — {len(entries)} pozycji."))
                        for entry in entries:
                            url = entry.get("webpage_url") or entry.get("original_url") or entry.get("url")
                            if url and not str(url).startswith(("http://", "https://")):
                                if str(url).startswith("tvp:"):
                                    self.events.put(("log", f"Pominięto wpis wewnętrzny bez adresu strony: {entry.get('title') or url}"))
                                    continue
                                url = "https://vod.tvp.pl/" + str(url).lstrip("/")
                            if url:
                                expanded.append((iid, url, entry.get("title") or entry.get("id") or "Odcinek"))
                    else:
                        expanded.append((iid, item["url"], info.get("title") or item["title"]))
                except Exception as exc:
                    self.events.put(("state", iid, "Błąd analizy", "—", "—"))
                    safe_url = urlparse(item["url"])
                    safe_address = f"{safe_url.scheme}://{safe_url.netloc}{safe_url.path}"
                    detail = f"Nie udało się przeanalizować adresu:\n{safe_address}\n\n{type(exc).__name__}: {exc}"
                    self.events.put(("log", detail.replace("\n", " | ")))
                    self.events.put(("analysis_error", detail))
            if not expanded: return
            self.events.put(("log", f"Do pobrania: {len(expanded)} materiałów. Równoległość: {max_workers}."))
            with ThreadPoolExecutor(max_workers=max_workers) as pool:
                futures = []
                for parent, url, title in expanded:
                    item = self.items.get(parent, {})
                    item_output = output_dir
                    if item.get("season_label"):
                        item_output = str(Path(output_dir) / safe_name(item["season_label"]))
                        Path(item_output).mkdir(parents=True, exist_ok=True)
                    futures.append(pool.submit(self._download_one, parent, url, title, item_output, quality))
                for future in as_completed(futures):
                    try: future.result()
                    except Exception as exc: self.events.put(("log", f"Błąd zadania: {exc}"))
        except Exception as exc:
            self.events.put(("log", f"Błąd kolejki: {exc}"))
        finally:
            self.events.put(("finished",))

    def _download_one(self, parent_id, url, title, output_dir, quality):
        if self.stop_event.is_set(): return
        row_id = f"{parent_id}-{abs(hash(url)) % 10000000}"
        self.events.put(("add_child", row_id, safe_name(title)))
        height = {"Do 1080p": 1080, "Do 720p": 720, "Do 480p": 480}.get(quality)
        fmt = f"bestvideo[height<={height}]+bestaudio/best[height<={height}]/best" if height else "bestvideo*+bestaudio/best"
        outtmpl = str(Path(output_dir) / "%(title).180B [%(id)s].%(ext)s")
        def hook(data):
            if self.stop_event.is_set(): raise Exception("Przerwano przez użytkownika")
            if data.get("status") == "downloading":
                total = data.get("total_bytes") or data.get("total_bytes_estimate")
                done = data.get("downloaded_bytes", 0)
                pct = f"{done / total * 100:.1f}%" if total else "Pobieranie…"
                self.events.put(("state", row_id, "Pobieranie", pct, f"{done / 1048576:.1f} MB"))
            elif data.get("status") == "finished":
                self.events.put(("state", row_id, "Łączenie / zapis", "100%", "Kończenie…"))
        opts = {"format": fmt, "outtmpl": outtmpl, "noplaylist": True, "windowsfilenames": True,
                "trim_file_name": 180, "progress_hooks": [hook], "logger": QueueLogger(self.events, row_id),
                "quiet": True, "no_warnings": False, "retries": 5, "fragment_retries": 5,
                "continuedl": True, "overwrites": False, "merge_output_format": "mp4",
                "ffmpeg_location": imageio_ffmpeg.get_ffmpeg_exe()}
        try:
            with yt_dlp.YoutubeDL(opts) as ydl: ydl.download([url])
            self.events.put(("state", row_id, "Zakończono", "100%", "—"))
        except Exception as exc:
            self.events.put(("state", row_id, "Błąd / niedostępny", "—", "—"))
            self.events.put(("log", f"{title}: {exc}"))

    def stop_downloads(self):
        self.stop_event.set()
        self.status_text.set("Wysłano polecenie zatrzymania kolejki.")

    def remove_selected(self):
        for iid in self.table.selection():
            self.table.delete(iid); self.items.pop(iid, None)

    def open_folder(self):
        folder = Path(self.output_dir.get()); folder.mkdir(parents=True, exist_ok=True)
        if sys.platform == "win32": os.startfile(str(folder))
        elif sys.platform == "darwin": subprocess.Popen(["open", str(folder)])
        else: subprocess.Popen(["xdg-open", str(folder)])

    def _show_analysis_error(self, detail):
        # Show the real extractor error in a visible window; the log remains available too.
        win = tk.Toplevel(self.root)
        win.title("FLIMBO TVP Downloader — szczegóły błędu")
        win.geometry("760x360")
        win.transient(self.root)
        frame = ttk.Frame(win, padding=12); frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Nie udało się przeanalizować linku. Szczegóły błędu:",
                  font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(0, 8))
        body = tk.Text(frame, wrap="word", font=("Consolas", 9), height=12)
        scroll = ttk.Scrollbar(frame, orient="vertical", command=body.yview)
        body.configure(yscrollcommand=scroll.set)
        body.pack(side="left", fill="both", expand=True); scroll.pack(side="right", fill="y")
        body.insert("1.0", detail); body.configure(state="disabled")
        ttk.Button(frame, text="Zamknij", command=win.destroy).pack(anchor="e", pady=(8, 0))
        win.lift()
        win.focus_force()

    def _log(self, message):
        self.log.configure(state="normal"); self.log.insert("end", message + "\n")
        self.log.see("end"); self.log.configure(state="disabled")

    def _poll_events(self):
        try:
            while True:
                event = self.events.get_nowait()
                if event[0] == "log": self._log(event[1])
                elif event[0] == "analysis_error":
                    self._show_analysis_error(event[1])
                elif event[0] == "series_loaded":
                    _, iid, title, seasons = event
                    self._show_series_picker(title, seasons)
                elif event[0] == "series_error":
                    win = getattr(self, "series_picker_window", None)
                    if win and win.winfo_exists(): win.destroy()
                    messagebox.showerror("Wybór sezonu", event[1])
                elif event[0] == "state":
                    _, iid, state, progress, size = event
                    if self.table.exists(iid):
                        vals = list(self.table.item(iid, "values"))
                        self.table.item(iid, values=(vals[0], state, progress, size))
                    else: self.table.insert("", "end", iid=iid, values=(iid, state, progress, size))
                elif event[0] == "add_child":
                    _, iid, title = event
                    if not self.table.exists(iid): self.table.insert("", "end", iid=iid, values=(title, "Oczekuje", "—", "—"))
                elif event[0] == "finished":
                    self.running = False
                    self.start_btn.configure(state="normal"); self.stop_btn.configure(state="disabled")
                    self.progress.stop()
                    self.status_text.set("Kolejka zakończona. Sprawdź statusy i komunikaty.")
        except queue.Empty: pass
        self.root.after(150, self._poll_events)

    def _on_close(self):
        if self.running and not messagebox.askyesno("Zamykanie", "Pobieranie jest aktywne. Zamknąć program?"): return
        self.stop_event.set(); self.root.destroy()

def main():
    root = tk.Tk()
    DownloaderApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()
