
import json
import urllib.request
import urllib.error

from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown

console = Console()

MODEL = "qwen2.5:1.5b"
OLLAMA_URL = "http://localhost:11434/api/chat"

SYSTEM_MESSAGE = {
    "role": "system",
    "content": (
        "Kamu adalah PANGID AI, asisten AI pribadi "
        "yang ramah, cerdas, dan membantu. "
        "Jawab menggunakan bahasa Indonesia yang mudah dipahami."
    )
}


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

    with urllib.request.urlopen(request, timeout=120) as response:
        result = json.loads(response.read().decode("utf-8"))

    return result["message"]["content"]


def main():
    history = [SYSTEM_MESSAGE.copy()]

    console.print(
        Panel(
            "[bold green]PANGID AI[/bold green]\n"
            "[dim]LOCAL AI SYSTEM • POWERED BY QWEN[/dim]",
            border_style="green"
        )
    )

    console.print(
        "[dim]Ketik exit untuk keluar.\n"
        "Ketik clear untuk membersihkan terminal dan riwayat.[/dim]\n"
    )

    while True:
        try:
            user_input = console.input(
                "[bold green]⌬ PANGID AI[/bold green] [dim]❯[/dim] "
            ).strip()

            if not user_input:
                continue

            if user_input.lower() in ("exit", "quit"):
                console.print("[green]PANGID AI dimatikan. Sampai jumpa![/green]")
                break

            if user_input.lower() == "clear":
                history = [SYSTEM_MESSAGE.copy()]
                console.clear()
                continue

            history.append({
                "role": "user",
                "content": user_input
            })

            console.print("[dim]PANGID sedang berpikir...[/dim]")

            answer = ask_ai(history)

            history.append({
                "role": "assistant",
                "content": answer
            })

            console.print(
                Panel(
                    Markdown(answer),
                    title="[bold green]PANGID AI[/bold green]",
                    border_style="green"
                )
            )

        except urllib.error.HTTPError as error:
            history.pop()
            console.print(f"[bold red]HTTP ERROR: {error.code}[/bold red]")
            console.print(error.read().decode("utf-8", errors="replace"))

        except urllib.error.URLError:
            history.pop()
            console.print(
                "[bold red]Ollama tidak dapat dihubungi.[/bold red]\n"
                "Pastikan Ollama sedang berjalan."
            )

        except KeyboardInterrupt:
            console.print("\n[yellow]Proses dihentikan.[/yellow]")
            break

        except Exception as error:
            history.pop()
            console.print(f"[red]ERROR: {error}[/red]")


if __name__ == "__main__":
    main()
