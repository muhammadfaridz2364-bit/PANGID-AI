
import os
import json
import urllib.request
import urllib.error

from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt
from rich.markdown import Markdown

load_dotenv()

API_KEY = os.getenv("OPENAI_API_KEY")
MODEL = os.getenv("OPENAI_MODEL", "gpt-5.5")

console = Console()

INSTRUCTIONS = """
Kamu adalah PANGID AI, asisten pribadi yang ramah,
pintar, dan ahli dalam Python, PowerShell, teknologi,
serta komputer.

Gunakan bahasa Indonesia dalam menjawab.
Berikan penjelasan yang mudah dipahami.
"""


def ask_ai(history):

    url = "https://api.openai.com/v1/responses"

    payload = {
        "model": MODEL,
        "instructions": INSTRUCTIONS,
        "input": history
    }

    data = json.dumps(payload).encode("utf-8")

    request = urllib.request.Request(
        url,
        data=data,
        headers={
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json"
        },
        method="POST"
    )

    with urllib.request.urlopen(request, timeout=90) as response:
        result = json.loads(response.read().decode("utf-8"))

    answers = []

    for item in result.get("output", []):
        if item.get("type") == "message":
            for content in item.get("content", []):
                if content.get("type") == "output_text":
                    answers.append(content.get("text", ""))

    return "\n".join(answers).strip() or "AI tidak memberikan jawaban."


def main():

    console.clear()

    console.print(
        Panel(
            "[bold green]PANGID AI v1.0[/bold green]\n"
            "[green]ARTIFICIAL INTELLIGENCE SYSTEM[/green]\n\n"
            "[bold white]SYSTEM : ONLINE[/bold white]\n"
            "[green]ENGINE : OPENAI RESPONSES API[/green]\n"
            "[green]SHELL  : POWERSHELL 7[/green]",
            title="[bold green]PANGID TECH[/bold green]",
            border_style="green"
        )
    )

    if not API_KEY:
        console.print("[bold red]API KEY TIDAK DITEMUKAN![/bold red]")
        return

    history = []

    console.print("\n[bold green]PANGID AI READY![/bold green]")
    console.print("[dim]Ketik exit untuk keluar.\nKetik clear untuk membersihkan terminal.[/dim]\n")

    while True:

        question = Prompt.ask("[bold green]⌬ PANGID AI[/bold green]")

        if question.lower() == "exit":
            console.print("[bold green]PANGID AI OFFLINE. Sampai jumpa![/bold green]")
            break

        if question.lower() == "clear":
            console.clear()
            continue

        if not question.strip():
            continue

        history.append({
            "role": "user",
            "content": question
        })

        try:

            with console.status("[bold green]AI sedang berpikir...[/bold green]"):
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

            details = error.read().decode("utf-8", errors="replace")
            console.print(f"\n[bold red]API ERROR {error.code}[/bold red]")
            console.print(details)

            history.pop()

        except urllib.error.URLError as error:

            console.print(f"\n[bold red]NETWORK ERROR:[/bold red] {error.reason}")
            history.pop()

        except Exception as error:

            console.print(f"\n[bold red]ERROR:[/bold red] {error}")
            history.pop()


if __name__ == "__main__":
    main()
