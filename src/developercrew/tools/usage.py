# Tokens and API list price per ticket from Claude Code's transcripts (crewkit.usage): a ticket totals every
# subagent whose label names its key (`Build: ABC-123`); the Lead's own calls count only in the folder's total.
import json
from datetime import date
from pathlib import Path

import click
from crewkit import usage


def folder_of(start: Path) -> Path:
    """The folder whose sessions to read: the first of start and its parents that Claude Code ran in, since
    a session is keyed by the folder it started in (the target repository, not its agents/)."""
    start = Path(start).resolve()
    for d in (start, *start.parents):
        if usage.sessions(d):
            return d
    return start


def sessions(folder: Path, since: date | None = None) -> list[Path]:
    found = usage.sessions(folder)
    if since:
        found = [s for s in found if date.fromtimestamp(s.stat().st_mtime) >= since]
    return found


def tickets(folder: Path, since: date | None = None, key: str = usage.TICKET) -> dict:
    """Per-ticket rows and the totals across the folder's sessions."""
    reps = [usage.report(s, "all", top=0) for s in sessions(folder, since)]
    rows = usage.by_key(reps, pattern=key)
    every = {"tokens": sum(r["total"]["tokens"] for r in reps), "nanos": sum(r["total"]["nanos"] for r in reps),
             "unpriced": sum(r["total"]["unpriced"] for r in reps)}
    keyed = {"tokens": sum(r["tokens"] for r in rows.values()), "nanos": sum(r["nanos"] for r in rows.values()),
             "agents": sum(r["agents"] for r in rows.values())}
    for t in (every, keyed):  # summed in nano-dollars, so the total's cents match its rows' and the cycle line's
        t["usd"] = usage.cycle_usd(t["nanos"])
    return {"folder": str(folder), "sessions": len(reps), "tickets": rows, "total": keyed, "all": every}


def ticket_line(key: str, row: dict | None) -> str:
    row = row or {"tokens": 0, "usd": 0.0}
    return f"{key}: {usage.tokens_text(row['tokens'])} tokens · API price: {usage.usd_text(row['usd'])}"


def table(data: dict) -> str:
    out = ["| Ticket | Agents | Tokens | API price |", "|---|---|---|---|"]
    out += [f"| {k} | {r['agents']} | {usage.tokens_text(r['tokens'])} | {usage.usd_text(r['usd'])} |"
            for k, r in data["tickets"].items()]
    t, a = data["total"], data["all"]
    out.append(f"| Total | {t['agents']} | {usage.tokens_text(t['tokens'])} | {usage.usd_text(t['usd'])} |")
    note = f", {a['unpriced']} calls unpriced" if a["unpriced"] else ""
    out += ["", f"All {data['sessions']} sessions of {data['folder']}, the Lead and unticketed agents included: "
                f"{usage.tokens_text(a['tokens'])} tokens · API price: {usage.usd_text(a['usd'])}{note}"]
    return "\n".join(out)


@click.command("usage")
@click.option("--dir", "start", default=".", type=click.Path(file_okay=False, path_type=Path),
              help="The folder the sessions ran in, or one inside it (default: here).")
@click.option("--since", type=click.DateTime(["%Y-%m-%d"]), help="Only sessions last written on or after this date.")
@click.option("--key", default=usage.TICKET, show_default=True,
              help="The pattern a ticket key matches, such as 'ABC-\\d+' for one Linear team.")
@click.option("--ticket", help="Print one ticket's line, for the report that closes it.")
@click.option("--line", "cycle", is_flag=True, help="Print the current /developer cycle's total line.")
@click.option("--session", help="With --line, the session id to read instead of the newest.")
@click.option("--json", "as_json", is_flag=True, help="Print JSON.")
def cli(start, since, key, ticket, cycle, session, as_json):
    """Tokens and API list price per Linear ticket across a folder's Claude Code sessions."""
    folder = folder_of(start)
    if cycle:
        found = [usage.session_path(session)] if session else usage.sessions(folder)
        if not found or found[-1] is None:
            raise click.ClickException(f"no Claude Code session {session}" if session
                                       else f"no Claude Code session under {usage.project_dir(folder)}")
        rep = usage.report(found[-1], "cycle", top=0, command="/developer")
        click.echo(json.dumps(rep["total"], indent=1) if as_json else usage.line(rep))
        return
    data = tickets(folder, since.date() if since else None, key)
    if ticket:
        row = data["tickets"].get(ticket)
        click.echo(json.dumps({ticket: row}, indent=1) if as_json else ticket_line(ticket, row))
    else:
        click.echo(json.dumps(data, indent=1) if as_json else table(data))
