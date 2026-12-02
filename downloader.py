import gc
import logging
import os
import re
import shutil
import stat
import sys
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from PySide6.QtCore import QThread, Signal


class _DownloadCancelled(Exception):
    """İndirme iptal edildi."""


class DownloadWorker(QThread):
    """yt-dlp işlerini arayüz thread'inden ayrı çalıştırır."""

    progress = Signal(float, str)
    playlist_found = Signal(int)
    single_video_ready = Signal()
    completed = Signal(str)
    failed = Signal(str)

    def __init__(self, url, format_type, task, playlist_mode=None):
        super().__init__()
        self.url = url
        self.format_type = format_type
        self.task = task
        self.playlist_mode = playlist_mode
        self._cancel_event = threading.Event()
        self._active_processes = set()
        self._proc_lock = threading.Lock()

    @property
    def cancel_requested(self):
        return self._cancel_event.is_set()

    def cancel(self):
        self._cancel_event.set()
        with self._proc_lock:
            for proc in list(self._active_processes):
                try:
                    proc.kill()
                except OSError:
                    pass

    def run(self):
        try:
            import yt_dlp

            if self.task == "probe":
                self._check_playlist(yt_dlp)
            elif self.task == "download":
                self._download(yt_dlp)
            else:
                raise ValueError(f"Bilinmeyen işlem: {self.task}")

        except Exception as exc:
            if self.cancel_requested:
                return

            logging.exception("İndirme işlemi başarısız oldu")
            self.failed.emit(str(exc))

    def _check_playlist(self, yt_dlp):
        if self._url_has_playlist_marker(self.url):
            self.playlist_found.emit(0)
            return

        options = {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": True,
            "socket_timeout": 6,
            "retries": 1,
        }

        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(self.url, download=False)

        if self.cancel_requested:
            return

        entries = info.get("entries")
        is_playlist = info.get("_type") == "playlist" or entries is not None

        if is_playlist:
            self.playlist_found.emit(0)
        else:
            self.single_video_ready.emit()

    @staticmethod
    def _url_has_playlist_marker(url):
        try:
            parsed = urlsplit(url)
            query = parse_qs(parsed.query)

            if query.get("list"):
                return True

            return "/playlist" in parsed.path.lower()
        except ValueError:
            return False

    def _build_tracked_popen(self):
        """yt-dlp ve FFmpeg alt süreçlerini iptal anında öldürebilmek için izler."""
        import yt_dlp.utils as ytdlp_utils

        worker = self
        orig_popen = ytdlp_utils.Popen

        class TrackedPopen(orig_popen):
            def __init__(self, *args, **kwargs):
                if worker.cancel_requested:
                    raise _DownloadCancelled("İndirme iptal edildi.")
                super().__init__(*args, **kwargs)
                with worker._proc_lock:
                    worker._active_processes.add(self)
                if worker.cancel_requested:
                    try:
                        self.kill()
                    except OSError:
                        pass

            def wait(self, *args, **kwargs):
                try:
                    return super().wait(*args, **kwargs)
                finally:
                    with worker._proc_lock:
                        worker._active_processes.discard(self)

            def communicate(self, *args, **kwargs):
                try:
                    return super().communicate(*args, **kwargs)
                finally:
                    with worker._proc_lock:
                        worker._active_processes.discard(self)

        return ytdlp_utils, orig_popen, TrackedPopen

    def _download(self, yt_dlp):
        if self.format_type not in ("mp3", "mp4"):
            raise ValueError("Format mp3 veya mp4 olmalıdır.")

        folder_name = (
            "MP3_Muzikler" if self.format_type == "mp3" else "MP4_Videolar"
        )
        download_dir = self.download_directory(folder_name)
        download_dir.mkdir(parents=True, exist_ok=True)

        temp_root = Path(tempfile.gettempdir()) / "MZKDownloader_temp"
        temp_root.mkdir(parents=True, exist_ok=True)
        partial_dir = Path(
            tempfile.mkdtemp(prefix="partial-", dir=temp_root)
        )

        options = {
            "quiet": True,
            "no_warnings": True,
            "outtmpl": str(partial_dir / "%(title)s [%(id)s].%(ext)s"),
            "progress_hooks": [self._progress_hook],
            "postprocessor_hooks": [self._postprocessor_hook],
            "socket_timeout": 8,
            "retries": 2,
            "fragment_retries": 2,
            "file_access_retries": 1,
        }

        if self.playlist_mode == "single":
            options["noplaylist"] = True

        if self.format_type == "mp3":
            options.update({
                "format": "bestaudio/best",
                "postprocessors": [{
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": "192",
                }],
            })
        else:
            options.update({
                "format": (
                    "bestvideo[ext=mp4]+bestaudio[ext=m4a]"
                    "/best[ext=mp4]/best"
                ),
                "merge_output_format": "mp4",
            })

        ffmpeg_path = self._ffmpeg_path()
        if ffmpeg_path is not None:
            options["ffmpeg_location"] = str(ffmpeg_path)

        ytdlp_utils, orig_popen, tracked_popen = self._build_tracked_popen()
        published_files = []

        try:
            ytdlp_utils.Popen = tracked_popen
            try:
                with yt_dlp.YoutubeDL(options) as ydl:
                    ydl.download([self.url])
            except Exception:
                if not self.cancel_requested:
                    raise
            finally:
                ytdlp_utils.Popen = orig_popen
                gc.collect()

            if self.cancel_requested:
                return

            files_to_publish = sorted(
                path for path in partial_dir.rglob("*") if path.is_file()
            )

            try:
                for source in files_to_publish:
                    if self.cancel_requested:
                        raise _DownloadCancelled

                    destination = self._unique_destination(
                        download_dir,
                        source.name,
                    )
                    shutil.move(str(source), str(destination))
                    published_files.append(destination)

                if self.cancel_requested:
                    raise _DownloadCancelled

            except _DownloadCancelled:
                self._remove_published_files(published_files)
                return

            except Exception:
                self._remove_published_files(published_files)
                raise

        finally:
            gc.collect()
            self._remove_partial_directory(partial_dir)

        if not self.cancel_requested:
            self.completed.emit(str(download_dir))

    def _postprocessor_hook(self, data):
        if self.cancel_requested:
            raise _DownloadCancelled("İndirme iptal edildi.")

    @staticmethod
    def _unique_destination(download_dir, filename):
        destination = download_dir / filename
        if not destination.exists():
            return destination

        stem = destination.stem
        suffix = destination.suffix
        index = 1

        while True:
            candidate = download_dir / f"{stem} ({index}){suffix}"
            if not candidate.exists():
                return candidate
            index += 1

    @staticmethod
    def _remove_published_files(files):
        for path in reversed(files):
            try:
                path.unlink(missing_ok=True)
            except OSError:
                logging.exception(
                    "İptal edilen indirme çıktısı silinemedi: %s",
                    path,
                )

    @staticmethod
    def _make_writable_and_retry(function, path, exc_info):
        os.chmod(path, stat.S_IWRITE)
        function(path)

    @classmethod
    def _remove_partial_directory(cls, partial_dir):
        if not partial_dir.exists():
            return

        for attempt in range(25):
            try:
                shutil.rmtree(
                    partial_dir,
                    onerror=cls._make_writable_and_retry,
                )
                return
            except OSError:
                gc.collect()
                if attempt == 24:
                    logging.exception(
                        "Geçici indirme klasörü silinemedi: %s",
                        partial_dir,
                    )
                    return
                time.sleep(0.2)

    @classmethod
    def cleanup_stale_temp_dirs(cls):
        """Önceki beklenmedik kapanmalardan kalan geçici klasörleri süpürür."""
        temp_root = Path(tempfile.gettempdir()) / "MZKDownloader_temp"
        if not temp_root.exists():
            return

        for entry in temp_root.iterdir():
            if entry.is_dir() and entry.name.startswith("partial-"):
                shutil.rmtree(
                    entry,
                    ignore_errors=True,
                    onerror=cls._make_writable_and_retry,
                )

    def _progress_hook(self, data):
        if self.cancel_requested:
            raise _DownloadCancelled("İndirme iptal edildi.")

        if data.get("status") == "downloading":
            raw_percent = data.get("_percent_str", "0%")
            raw_percent = re.sub(
                r"\x1b\[[0-?]*[ -/]*[@-~]",
                "",
                raw_percent,
            ).replace("%", "").strip()

            try:
                percent = float(raw_percent)
            except ValueError:
                percent = 0.0

            filename = os.path.basename(data.get("filename", "Dosya"))
            self.progress.emit(percent, filename)

        elif data.get("status") == "finished":
            self.progress.emit(100.0, "::PROCESSING::")

    @staticmethod
    def download_directory(folder_name):
        return DownloadWorker._app_directory() / folder_name

    @staticmethod
    def _app_directory():
        if getattr(sys, "frozen", False):
            return Path(sys.executable).resolve().parent

        return Path(__file__).resolve().parent

    @classmethod
    def _ffmpeg_path(cls):
        app_dir = cls._app_directory()
        for candidate in (
            app_dir / "Tools" / "ffmpeg.exe",
            app_dir / "_internal" / "Tools" / "ffmpeg.exe",
        ):
            if candidate.exists():
                return candidate
        return None