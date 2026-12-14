#!/usr/bin/env python3
"""ClipGenius AI — one-click launcher.

Start de backend en de studio, installeert eenmalig wat ontbreekt (FFmpeg,
Python-afhankelijkheden, frontend-afhankelijkheden) en opent de browser.

Gebruik:
    python launcher.py              # normaal starten
    python launcher.py --check      # starten, controleren en weer stoppen
    python launcher.py --no-browser # niet automatisch de browser openen
"""

from __future__ import annotations

import argparse
import hashlib
import os
import platform
import re
import shutil
import signal
import socket
import subprocess
import sys
import tarfile
import time
import urllib.request
import webbrowser
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
VENV = ROOT / ".venv"
TOOLS = ROOT / ".tools"
LOGS = ROOT / "logs"
FONTS = ROOT / "assets" / "fonts"

IS_WIN = os.name == "nt"
IS_MAC = sys.platform == "darwin"
MACHINE = platform.machine().lower()

FFMPEG_URLS = {
    "win": "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip",
    "linux": "https://johnvansickle.com/ffmpeg/releases/ffmpeg-release-amd64-static.tar.xz",
}
DEJAVU_URL = "https://github.com/dejavu-fonts/dejavu-fonts/releases/download/version_2_37/dejavu-fonts-ttf-2.37.zip"


class LauncherError(RuntimeError):
    pass


def say(message: str = "") -> None:
    print(message, flush=True)


def download(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    say(f"  downloaden: {url}")
    request = urllib.request.Request(url, headers={"User-Agent": "ClipGenius-launcher/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=120) as response, dest.open("wb") as handle:
            total = int(response.headers.get("Content-Length") or 0)
            copied = 0
            next_mark = 10
            while True:
                chunk = response.read(1024 * 256)
                if not chunk:
                    break
                handle.write(chunk)
                copied += len(chunk)
                if total:
                    percent = int(copied * 100 / total)
                    if percent >= next_mark:
                        say(f"  {percent}%")
                        next_mark = percent + 20
    except OSError as exc:
        raise LauncherError(
            f"Downloaden mislukt ({url}). Controleer je internetverbinding. Details: {exc}"
        ) from exc
    return dest


def run(
    command: list[str],
    *,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
    timeout: float | None = None,
    label: str | None = None,
) -> subprocess.CompletedProcess[str]:
    try:
        result = subprocess.run(
            command,
            cwd=str(cwd) if cwd else None,
            env=env,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=timeout,
        )
    except FileNotFoundError as exc:
        raise LauncherError(f"{command[0]} is niet gevonden. Is het geïnstalleerd?") from exc
    except subprocess.TimeoutExpired as exc:
        raise LauncherError(f"{label or command[0]} duurde te lang.") from exc
    if result.returncode != 0:
        tail = "\n".join(
            ((result.stdout or "") + "\n" + (result.stderr or "")).strip().splitlines()[-12:]
        )
        raise LauncherError(f"{label or 'Stap'} mislukt:\n{tail}")
    return result


def free_port(preferred: int) -> int:
    for port in range(preferred, preferred + 30):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind(("127.0.0.1", port))
            except OSError:
                continue
            return port
    raise LauncherError("Geen vrije poort gevonden tussen 8000 en 8030.")


def venv_python() -> Path:
    return VENV / ("Scripts/python.exe" if IS_WIN else "bin/python")


def ensure_env_file() -> None:
    env_file = ROOT / ".env"
    example = ROOT / ".env.example"
    if env_file.exists() or not example.exists():
        return
    env_file.write_text(example.read_text(encoding="utf-8"), encoding="utf-8")
    say("  .env aangemaakt vanuit .env.example (vul later je OPENAI_API_KEY in).")


def ensure_venv() -> Path:
    python = venv_python()
    if python.is_file():
        return python
    say("Python-omgeving aanmaken (eenmalig)…")
    base = shutil.which("python3") or shutil.which("python") or sys.executable
    run([base, "-m", "venv", str(VENV)], label="Python-omgeving aanmaken")
    if not python.is_file():
        raise LauncherError("De Python-omgeving kon niet worden aangemaakt.")
    return python


def ensure_python_deps(python: Path) -> None:
    requirements = BACKEND / "requirements.txt"
    if not requirements.is_file():
        raise LauncherError("backend/requirements.txt ontbreekt.")
    marker = VENV / ".deps-sha256"
    digest = hashlib.sha256(requirements.read_bytes()).hexdigest()
    if marker.is_file() and marker.read_text(encoding="utf-8").strip() == digest:
        check = subprocess.run(
            [str(python), "-c", "import fastapi, sqlalchemy, yt_dlp, numpy, httpx"],
            capture_output=True,
            text=True,
        )
        if check.returncode == 0:
            return
    say("Backend-afhankelijkheden installeren (eenmalig, kan even duren)…")
    run([str(python), "-m", "pip", "install", "-q", "--upgrade", "pip"], label="pip upgraden")
    run(
        [str(python), "-m", "pip", "install", "-q", "-r", str(requirements)],
        timeout=1800,
        label="Backend-afhankelijkheden installeren",
    )
    marker.write_text(digest, encoding="utf-8")


def ensure_ffmpeg() -> tuple[Path, Path]:
    configured = os.environ.get("FFMPEG_BIN")
    configured_probe = os.environ.get("FFPROBE_BIN")
    if (
        configured
        and configured_probe
        and Path(configured).is_file()
        and Path(configured_probe).is_file()
    ):
        return Path(configured), Path(configured_probe)

    local_ffmpeg = TOOLS / ("ffmpeg.exe" if IS_WIN else "ffmpeg")
    local_probe = TOOLS / ("ffprobe.exe" if IS_WIN else "ffprobe")
    if local_ffmpeg.is_file() and local_probe.is_file():
        return local_ffmpeg, local_probe

    on_path = shutil.which("ffmpeg")
    probe_on_path = shutil.which("ffprobe")
    if on_path and probe_on_path:
        return Path(on_path), Path(probe_on_path)

    say("FFmpeg is nog niet geïnstalleerd; eenmalig ophalen…")
    TOOLS.mkdir(parents=True, exist_ok=True)

    if IS_WIN:
        archive = download(FFMPEG_URLS["win"], TOOLS / "ffmpeg-windows.zip")
        target = TOOLS / "ffmpeg-windows"
        with zipfile.ZipFile(archive) as bundle:
            bundle.extractall(target)
        ffmpeg_exe = next(target.rglob("ffmpeg.exe"), None)
        probe_exe = next(target.rglob("ffprobe.exe"), None)
        if not ffmpeg_exe or not probe_exe:
            raise LauncherError("FFmpeg-bundle bevat geen ffmpeg.exe/ffprobe.exe.")
        shutil.copy2(ffmpeg_exe, local_ffmpeg)
        shutil.copy2(probe_exe, local_probe)
        return local_ffmpeg, local_probe

    if IS_MAC:
        brew = shutil.which("brew")
        if not brew:
            raise LauncherError(
                "Installeer FFmpeg met Homebrew:\n"
                "  /bin/bash -c \"$(curl -fsSL https://brew.sh)\"\n"
                "  brew install ffmpeg\n"
                "of installeer FFmpeg vanaf ffmpeg.org en start daarna opnieuw."
            )
        say("FFmpeg via Homebrew installeren (kan enkele minuten duren)…")
        run([brew, "install", "ffmpeg"], timeout=1800, label="FFmpeg via Homebrew")
        installed = shutil.which("ffmpeg")
        installed_probe = shutil.which("ffprobe")
        if not installed or not installed_probe:
            raise LauncherError("Homebrew kon FFmpeg niet installeren.")
        return Path(installed), Path(installed_probe)

    if MACHINE not in {"x86_64", "amd64"}:
        raise LauncherError(
            "Automatische FFmpeg-installatie is alleen voor x86_64. Installeer FFmpeg "
            "via je package manager (bijv. sudo apt install ffmpeg) en start opnieuw."
        )
    archive = download(FFMPEG_URLS["linux"], TOOLS / "ffmpeg.tar.xz")
    with tarfile.open(archive, "r:xz") as bundle:
        bundle.extractall(TOOLS)
    roots = sorted(
        (path for path in TOOLS.iterdir() if path.is_dir() and path.name.startswith("ffmpeg-")),
        key=lambda path: path.stat().st_mtime,
    )
    for root in reversed(roots):
        ffmpeg_exe = root / "ffmpeg"
        probe_exe = root / "ffprobe"
        if ffmpeg_exe.is_file() and probe_exe.is_file():
            shutil.copy2(ffmpeg_exe, local_ffmpeg)
            shutil.copy2(probe_exe, local_probe)
            local_ffmpeg.chmod(0o755)
            local_probe.chmod(0o755)
            return local_ffmpeg, local_probe
    raise LauncherError("Het FFmpeg-archief bevat geen bruikbare binaries.")


def ensure_fonts() -> None:
    FONTS.mkdir(parents=True, exist_ok=True)
    if any(path.suffix.lower() in {".ttf", ".otf"} for path in FONTS.glob("*")):
        return
    say("Lettertypen voor ondertitels ophalen…")
    archive = download(DEJAVU_URL, TOOLS / "dejavu.zip")
    with zipfile.ZipFile(archive) as bundle:
        wanted = {"DejaVuSans-Bold.ttf", "DejaVuSans.ttf"}
        found = False
        for name in bundle.namelist():
            filename = Path(name).name
            if filename in wanted:
                (FONTS / filename).write_bytes(bundle.read(name))
                found = True
        if not found:
            raise LauncherError("Het lettertype-archief bevat geen DejaVu-lettertypen.")


def ensure_node() -> Path:
    node = shutil.which("node")
    npm = shutil.which("npm")
    if not node or not npm:
        raise LauncherError(
            "Node.js 20+ ontbreekt. Installeer het via https://nodejs.org (LTS) en start opnieuw."
        )
    version = run([node, "--version"], label="Node-versie").stdout.strip()
    match = re.match(r"v(\d+)", version)
    major = int(match.group(1)) if match else 0
    if major < 18:
        raise LauncherError(
            f"Je Node.js is te oud ({version}). Installeer Node.js 20 LTS via https://nodejs.org."
        )
    return Path(node)


def npm_command(*arguments: str) -> list[str]:
    npm = shutil.which("npm")
    if not npm:
        raise LauncherError("npm is niet gevonden. Installeer Node.js via https://nodejs.org.")
    if IS_WIN:
        return [os.environ.get("COMSPEC", "cmd.exe"), "/c", "npm", *arguments]
    return [npm, *arguments]


def ensure_frontend(node: Path) -> Path:
    next_bin = FRONTEND / "node_modules" / "next" / "dist" / "bin" / "next"
    if next_bin.is_file():
        return next_bin
    say("Frontend-afhankelijkheden installeren (eenmalig, kan even duren)…")
    lock = FRONTEND / "package-lock.json"
    arguments = ["ci"] if lock.is_file() else ["install"]
    run(npm_command(*arguments), cwd=FRONTEND, timeout=1800, label="npm installeren")
    if not next_bin.is_file():
        raise LauncherError("De frontend-afhankelijkheden zijn niet compleet geïnstalleerd.")
    return next_bin


def spawn(
    command: list[str],
    *,
    cwd: Path,
    env: dict[str, str],
    log_path: Path,
) -> tuple[subprocess.Popen[str], object]:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    handle = log_path.open("w", encoding="utf-8", errors="replace")
    handle.write(f"\n=== {time.strftime('%Y-%m-%d %H:%M:%S')} — {' '.join(command)} ===\n")
    handle.flush()
    options: dict = {
        "cwd": str(cwd),
        "env": env,
        "stdin": subprocess.DEVNULL,
        "stdout": handle,
        "stderr": subprocess.STDOUT,
    }
    if IS_WIN:
        options["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        options["start_new_session"] = True
    return subprocess.Popen(command, **options), handle


def stop(process: subprocess.Popen[str]) -> None:
    if process.poll() is not None:
        return
    if IS_WIN:
        subprocess.run(
            ["taskkill", "/PID", str(process.pid), "/T", "/F"],
            capture_output=True,
            text=True,
        )
    else:
        try:
            os.killpg(os.getpgid(process.pid), signal.SIGTERM)
        except (ProcessLookupError, PermissionError):
            pass
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()


def tail(path: Path, lines: int = 18) -> str:
    try:
        content = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return "(geen log)"
    return "\n".join(content[-lines:])


def wait_for(url: str, seconds: float, label: str, log_path: Path) -> None:
    deadline = time.time() + seconds
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=3) as response:
                if response.status < 500:
                    return
        except OSError:
            pass
        time.sleep(1)
    raise LauncherError(
        f"{label} startte niet binnen {seconds:.0f} seconden.\n"
        f"Laatste logregels ({log_path.name}):\n{tail(log_path)}"
    )


def lan_address() -> str | None:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        return sock.getsockname()[0]
    except OSError:
        return None
    finally:
        sock.close()


def print_qr(url: str) -> None:
    """Print an ASCII QR code using the backend environment (qrcode is installed there)."""
    python = venv_python()
    if not python.is_file():
        say("  (QR-code niet beschikbaar; open de link hierboven op je telefoon.)")
        return
    script = (
        "import qrcode; q=qrcode.QRCode(border=1); q.add_data(%r); "
        "q.make(fit=True); q.print_ascii(invert=True)" % url
    )
    try:
        result = subprocess.run(
            [str(python), "-c", script],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        result = None
    if result is not None and result.returncode == 0 and result.stdout.strip():
        print(result.stdout, flush=True)
        return
    say("  (QR-code niet beschikbaar; open de link hierboven op je telefoon.)")


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Start ClipGenius AI met één klik.")
    parser.add_argument("--check", action="store_true", help="Start, controleer en stop weer.")
    parser.add_argument("--no-browser", action="store_true", help="Open de browser niet.")
    parser.add_argument(
        "--local-only",
        action="store_true",
        help="Alleen op deze computer bereikbaar (niet via je telefoon).",
    )
    parser.add_argument("--no-qr", action="store_true", help="Geen QR-code tonen.")
    parser.add_argument("--port", type=int, default=3000, help="Poort voor de studio.")
    parser.add_argument(
        "--backend-port", type=int, default=8000, help="Poort voor de backend."
    )
    return parser.parse_args()


def main() -> int:
    args = parse_arguments()
    LOGS.mkdir(parents=True, exist_ok=True)

    say("ClipGenius AI starten…")
    say("")

    ensure_env_file()
    ensure_fonts()
    ffmpeg_bin, ffprobe_bin = ensure_ffmpeg()
    say(f"  FFmpeg: {ffmpeg_bin}")

    python = ensure_venv()
    ensure_python_deps(python)

    # Een vooraf gebouwde studio betekent: geen Node of npm nodig.
    use_static = (FRONTEND / "out" / "index.html").is_file()
    node = None
    next_bin = None
    if not use_static:
        node = ensure_node()
        next_bin = ensure_frontend(node)

    backend_port = free_port(args.backend_port)
    web_port = free_port(args.port)
    studio_host = "127.0.0.1" if args.local_only else "0.0.0.0"
    serve_port = web_port if use_static else backend_port

    backend_log = LOGS / "backend.log"
    frontend_log = LOGS / "frontend.log"

    backend_env = os.environ.copy()
    backend_env.update(
        {
            "FFMPEG_BIN": str(ffmpeg_bin),
            "FFPROBE_BIN": str(ffprobe_bin),
            "PYTHONUNBUFFERED": "1",
        }
    )
    if use_static:
        backend_env["SERVE_STATIC"] = "1"
        backend_env["STATIC_DIR"] = str(FRONTEND / "out")
    backend_host = studio_host if use_static else "127.0.0.1"
    backend, backend_handle = spawn(
        [
            str(python),
            "-m",
            "uvicorn",
            "app.main:app",
            "--app-dir",
            "backend",
            "--host",
            backend_host,
            "--port",
            str(serve_port),
        ],
        cwd=ROOT,
        env=backend_env,
        log_path=backend_log,
    )
    say(f"Backend starten op poort {serve_port}…")

    frontend = None
    frontend_handle = None
    try:
        wait_for(
            f"http://127.0.0.1:{serve_port}/api/health",
            90,
            "De backend",
            backend_log,
        )

        if use_static:
            say("Studio en verwerker draaien in één proces (zonder Node).")
        else:
            frontend_env = os.environ.copy()
            frontend_env.update(
                {
                    "BACKEND_URL": f"http://127.0.0.1:{backend_port}",
                    "NEXT_TELEMETRY_DISABLED": "1",
                }
            )
            frontend, frontend_handle = spawn(
                [str(node), str(next_bin), "dev", "-H", studio_host, "-p", str(web_port)],
                cwd=FRONTEND,
                env=frontend_env,
                log_path=frontend_log,
            )
            say(f"Studio starten op poort {web_port}…")
            wait_for(
                f"http://127.0.0.1:{web_port}/",
                180,
                "De studio",
                frontend_log,
            )

        studio = f"http://127.0.0.1:{web_port}"
        phone_url: str | None = None
        phone_port = serve_port if use_static else web_port
        if not args.local_only:
            address = lan_address()
            if address:
                phone_url = f"http://{address}:{phone_port}"
        say("")
        say("ClipGenius AI draait:")
        say(f"  Op deze computer: {studio}")
        if phone_url:
            say(f"  Op je telefoon:   {phone_url}")
            say("  Zet je telefoon op hetzelfde wifi-netwerk.")
            say("  Op je beginscherm: iPhone Deel (⤴) → Zet op beginscherm;")
            say("                      Android menu (⋮) → Toevoegen aan startscherm.")
            if IS_WIN:
                say(
                    "  Windows-vuurmuur: sta 'Particuliere netwerken' toe als daarom wordt "
                    "gevraagd."
                )
        else:
            say("  (Alleen op deze computer; verwijder --local-only voor je telefoon.)")
        say(f"  API:     http://127.0.0.1:{serve_port}/docs")
        say(f"  Logs:    {LOGS}")
        if phone_url and not args.check and not args.no_qr:
            say("")
            say("Scan met je telefoon:")
            print_qr(phone_url)
        say("")

        if args.check:
            say("Controle geslaagd: backend en studio zijn bereikbaar.")
            return 0

        if not args.no_browser:
            try:
                webbrowser.open(studio)
            except Exception:  # noqa: BLE001 - browser openen is optioneel
                say("Kon de browser niet openen; open de studio-link hierboven handmatig.")

        say("Laat dit venster open. Stoppen met Ctrl+C.")
        while True:
            time.sleep(1)
            if backend.poll() is not None:
                raise LauncherError(
                    "De backend is gestopt.\n" + tail(backend_log)
                )
            if frontend is not None and frontend.poll() is not None:
                raise LauncherError(
                    "De studio is gestopt.\n" + tail(frontend_log)
                )
    except KeyboardInterrupt:
        say("")
        say("Stoppen…")
        return 0
    finally:
        if frontend is not None:
            stop(frontend)
        if frontend_handle is not None:
            frontend_handle.close()
        stop(backend)
        backend_handle.close()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except LauncherError as error:
        print(f"\n[X] {error}\n", flush=True)
        if sys.stdin.isatty():
            try:
                input("Druk op Enter om te sluiten…")
            except EOFError:
                pass
        sys.exit(1)
