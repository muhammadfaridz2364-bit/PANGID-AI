
import json
import os
import ctypes
import subprocess
import urllib.request
import urllib.error

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.markdown import Markdown
from rich.align import Align
from rich import box

# ==========================================
# PANGID TECH // MATRIX CYBER EDITION
# ==========================================

console = Console()

MODEL = "qwen2.5:1.5b"
OLLAMA_URL = "http://localhost:11434/api/chat"

GREEN = "#39FF14"
DARK_GREEN = "#003B12"
WHITE = "#E5F5E8"
RED = "#FF3333"
YELLOW = "#FFE066"

SYSTEM_MESSAGE = {
    "role": "system",
    "content": (
        "Kamu adalah PANGID AI, asisten pribadi dari PANGID TECH. "
        "Kamu ramah, cerdas, teliti, dan membantu. "
        "Gunakan bahasa Indonesia yang mudah dipahami. "
        "Berikan jawaban yang jelas dan terstruktur."
    )
}


# ==========================================
# RAM MONITOR
# ==========================================

def get_ram_status():
    try:
        if os.name == "nt":

            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            memory = MEMORYSTATUSEX()
            memory.dwLength = ctypes.sizeof(MEMORYSTATUSEX)

            result = ctypes.windll.kernel32.GlobalMemoryStatusEx(
                ctypes.byref(memory)
            )

            if result:
                total = memory.ullTotalPhys / (1024 ** 3)
                available = memory.ullAvailPhys / (1024 ** 3)
                used = total - available

                return used, total, memory.dwMemoryLoad

        return None, None, None

    except Exception:
        return None, None, None


# ==========================================
# OLLAMA CONNECTION
# ==========================================

def ask_ai(history):

    payload = {
        "model": MODEL,
        "messages": history,
        "stream": False
    }

    data = json.dumps(payload).encode("utf-8")

    request = urllib.request.Request(
        OLLAMA_URL,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    with urllib.request.urlopen(request, timeout=180) as response:
        result = json.loads(response.read().decode("utf-8"))

    return result["message"]["content"]


# ==========================================
# AUTO CLEAN RAM
# ==========================================

def stop_model():

    console.print()
    console.print(
        Panel(
            "[bold yellow]MATRIX MEMORY CLEANER[/bold yellow]\n"
            "[white]Menghentikan model AI dari memori Ollama...[/white]",
            border_style=YELLOW
        )
    )

    try:
        result = subprocess.run(
            ["ollama", "stop", MODEL],
            capture_output=True,
            text=True,
            timeout=30
        )

        if result.returncode == 0:
            console.print(
                f"[bold green]✓ Model {MODEL} berhasil dihentikan.[/bold green]"
            )
        else:
            console.print(
                "[yellow]Model sudah tidak aktif atau tidak perlu dihentikan.[/yellow]"
            )

    except Exception as error:
        console.print(f"[red]Gagal menghentikan model: {error}[/red]")


# ==========================================
# SYSTEM HEADER
# ==========================================

def show_header():

    console.clear()

    title = Text()
    title.append("⌬ ", style=f"bold {GREEN}")
    title.append("PANGID AI", style=f"bold {GREEN}")
    title.append(" // MATRIX CYBER", style=f"bold white")

    subtitle = Text(
        "PANGID TECH  •  BUILD  •  CODE  •  INNOVATE",
        style=f"bold {GREEN}"
    )

    console.print(
        Panel(
            Align.center(
                Text.assemble(title, "\n", subtitle)
            ),
            border_style=GREEN,
            box=box.DOUBLE,
            padding=(1, 2)
        )
    )

    console.print(
        Panel(
            "[bold green]● SYSTEM ONLINE[/bold green]\n"
            f"[white]AI MODEL   : {MODEL}[/white]\n"
            "[white]AI ENGINE  : OLLAMA[/white]\n"
            "[white]CONNECTION : LOCALHOST[/white]\n"
            "[bold green]● AUTO CLEAN RAM ENABLED[/bold green]",
            title="[bold green]SYSTEM INFORMATION[/bold green]",
            border_style=GREEN
        )
    )


# ==========================================
# RAM DASHBOARD
# ==========================================

def show_ram():

    used, total, percent = get_ram_status()

    table = Table(
        title="MATRIX MEMORY MONITOR",
        box=box.ROUNDED,
        border_style=GREEN,
        header_style=f"bold {GREEN}"
    )

    table.add_column("INFORMATION", style="white")
    table.add_column("STATUS", style=f"bold {GREEN}")

    if total is not None:
        table.add_row("RAM USED", f"{used:.2f} GB")
        table.add_row("RAM TOTAL", f"{total:.2f} GB")
        table.add_row("RAM USAGE", f"{percent}%")
        table.add_row(
            "RAM AVAILABLE",
            f"{total - used:.2f} GB"
        )
    else:
        table.add_row("RAM STATUS", "Tidak dapat dibaca")

    console.print(table)


# ==========================================
# INTERACTIVE MENU
# ==========================================

def show_menu():

    table = Table(
        title="MATRIX CONTROL CENTER",
        box=box.DOUBLE_EDGE,
        border_style=GREEN,
        header_style=f"bold {GREEN}",
        expand=True
    )

    table.add_column("KEY", justify="center", style=f"bold {GREEN}")
    table.add_column("COMMAND", style="bold white")
    table.add_column("FUNCTION", style="dim white")

    table.add_row("1", "NEW CHAT", "Percakapan baru")
    table.add_row("2", "CLEAR", "Bersihkan tampilan")
    table.add_row("3", "RAM STATUS", "Monitor penggunaan RAM")
    table.add_row("4", "STOP AI", "Hentikan model dari RAM")
    table.add_row("5", "SETTINGS", "Informasi konfigurasi")
    table.add_row("6", "EXIT", "Keluar dan bersihkan model")

    console.print(table)


# ==========================================
# CHAT DISPLAY
# ==========================================

def show_user_message(message):

    console.print(
        Panel(
            Text(message, style=WHITE),
            title=f"[bold white]YOU[/bold white]",
            border_style="white",
            box=box.ROUNDED
        )
    )


def show_ai_message(message):

    console.print(
        Panel(
            Markdown(message),
            title=f"[bold {GREEN}]⌬ PANGID AI[/bold {GREEN}]",
            border_style=GREEN,
            box=box.ROUNDED
        )
    )


# ==========================================
# SETTINGS
# ==========================================

def show_settings():

    console.print(
        Panel(
            f"[green]PROJECT[/green]    : PANGID AI v2.0\n"
            f"[green]MODEL[/green]      : {MODEL}\n"
            "[green]ENGINE[/green]     : Ollama\n"
            "[green]API KEY[/green]    : Not Required\n"
            "[green]CONNECTION[/green] : Local\n"
            "[green]THEME[/green]      : Matrix Neon Green\n"
            "[green]MEMORY[/green]     : Auto Clean Enabled",
            title="[bold green]SYSTEM SETTINGS[/bold green]",
            border_style=GREEN
        )
    )


# ==========================================
# MAIN APPLICATION
# ==========================================

def main():

    history = [SYSTEM_MESSAGE.copy()]

    show_header()
    show_menu()

    console.print(
        "\n[bold green]MATRIX CORE READY.[/bold green]"
    )

    try:

        while True:

            user_input = console.input(
                "\n[bold green]⌬ PANGID[/bold green] [white]❯ [/white]"
            ).strip()

            if not user_input:
                continue

            command = user_input.lower()

            # NEW CHAT
            if command in ("1", "/new", "new"):
                history = [SYSTEM_MESSAGE.copy()]
                console.print(
                    "[bold green]✓ Percakapan baru dimulai.[/bold green]"
                )
                continue

            # CLEAR
            if command in ("2", "/clear", "clear"):
                show_header()
                show_menu()
                console.print(
                    "[green]✓ Tampilan dibersihkan.[/green]"
                )
                continue

            # RAM STATUS
            if command in ("3", "/ram", "ram"):
                show_ram()
                continue

            # STOP AI
            if command in ("4", "/stop", "stop"):
                stop_model()
                continue

            # SETTINGS
            if command in ("5", "/settings", "settings"):
                show_settings()
                continue

            # EXIT
            if command in ("6", "exit", "quit", "/exit"):
                break

            # CHAT WITH AI
            show_user_message(user_input)

            history.append({
                "role": "user",
                "content": user_input
            })

            try:

                with console.status(
                    f"[bold {GREEN}]⌬ PANGID AI sedang berpikir...[/bold {GREEN}]",
                    spinner="dots"
                ):
                    answer = ask_ai(history)

                history.append({
                    "role": "assistant",
                    "content": answer
                })

                show_ai_message(answer)

            except urllib.error.HTTPError as error:

                history.pop()

                console.print(
                    f"[bold red]HTTP ERROR: {error.code}[/bold red]"
                )

                console.print(
                    error.read().decode("utf-8", errors="replace")
                )

            except urllib.error.URLError:

                history.pop()

                console.print(
                    "[bold red]OLLAMA CONNECTION FAILED[/bold red]\n"
                    "Pastikan aplikasi Ollama sedang berjalan."
                )

            except Exception as error:

                history.pop()

                console.print(
                    f"[bold red]SYSTEM ERROR: {error}[/bold red]"
                )

    except KeyboardInterrupt:

        console.print(
            "\n[yellow]Perintah penghentian diterima.[/yellow]"
        )

    finally:

        stop_model()

        console.print(
            Panel(
                "[bold green]PANGID AI OFFLINE[/bold green]\n"
                "[white]MATRIX SYSTEM SHUTDOWN COMPLETE[/white]\n"
                "[green]THANK YOU FOR USING PANGID TECH[/green]",
                border_style=GREEN,
                box=box.DOUBLE
            )
        )


# ==========================================
# START
# ==========================================

if __name__ == "__main__":
    main()
