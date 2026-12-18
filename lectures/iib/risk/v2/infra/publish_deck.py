"""Publish a rendered IIB risk-management deck to Posit Connect Cloud as static content.

Same approach as lectures/genesis/sdb/infra/publish_deck.py: render locally, ship plain
HTML, so Connect Cloud never has to install R packages or read the case workbooks.

What the staging copy fixes:
  * rsconnect skips dot-prefixed files, and the decks are `.01.qmd` / `.02.qmd` / `.03.qmd`,
    so the deck becomes `index.html` and its `.0N_files/` becomes `index_files/`;
  * the decks take pictures from the shared `../img/`, which lies outside the bundle,
    so the referenced files are copied into the bundle and the `../` is dropped.

Usage (from anywhere):
    python publish_deck.py .01               # publish/update meeting 1
    python publish_deck.py .02 --render      # re-render first, then publish

Credentials come from the environment (never commit them):
    POSIT_CC_CLIENT_ID, POSIT_CC_CLIENT_SECRET, POSIT_CC_ACCOUNT
Generate them at connect.posit.cloud -> account -> Client Credentials.
Without them the script uses the Connect Cloud account rsconnect saved on an earlier run.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parent                      # lectures/iib/risk/v2, where the decks live
REPO = SRC.parents[3]
RECORD = HERE / "published.json"

RSCRIPT = os.environ.get("RSCRIPT", r"C:\Program Files\R\R-4.6.2\bin\Rscript.exe")
# rsconnect lives in the user library; the course's renv profile does not carry it.
RLIB = os.environ.get(
    "RSCONNECT_LIB", str(Path(os.environ.get("LOCALAPPDATA", "")) / "R" / "win-library" / "4.6")
)
# Rendering needs the course's renv profile library (readxl and friends).
RENDER_LIB = REPO / "renv/profiles/iib-risk/renv/library/windows/R-4.6/x86_64-w64-mingw32"

DEFAULTS = {
    ".01": ("iib-risk-01", "Ризик-менеджмент · Зустріч 1: Ідентифікація та оцінка ризиків"),
    ".02": ("iib-risk-02", "Ризик-менеджмент · Зустріч 2: Кількісна оцінка ризиків"),
    ".03": ("iib-risk-03", "Ризик-менеджмент · Зустріч 3: Рішення в умовах ризику"),
}

DEPLOY_R = r"""
lib <- Sys.getenv("RSCONNECT_LIB")
if (nzchar(lib)) .libPaths(c(lib, .libPaths()))
suppressMessages(library(rsconnect))

a <- commandArgs(trailingOnly = TRUE)
dir <- a[1]; name <- a[2]; title <- a[3]; recordDir <- a[4]

# With POSIT_CC_* set, (re)register the account; otherwise use the one rsconnect saved earlier.
account <- Sys.getenv("POSIT_CC_ACCOUNT")
if (nzchar(Sys.getenv("POSIT_CC_CLIENT_SECRET"))) {
  connectCloudClientCredentials(
    clientId     = Sys.getenv("POSIT_CC_CLIENT_ID"),
    clientSecret = Sys.getenv("POSIT_CC_CLIENT_SECRET"),
    accountName  = account,
    quiet        = TRUE
  )
} else {
  saved <- accounts(server = "connect.posit.cloud")$name
  if (!length(saved)) stop("No saved Connect Cloud account: set POSIT_CC_* and run again")
  if (!nzchar(account)) account <- saved[1]
}

deployApp(
  appDir         = dir,
  recordDir      = recordDir,
  appName        = name,
  appTitle       = title,
  appPrimaryDoc  = "index.html",
  server         = "connect.posit.cloud",
  account        = account,
  launch.browser = FALSE,
  forceUpdate    = TRUE,
  lint           = FALSE
)

d <- deployments(recordDir)
cat("DEPLOY_ID=", d$appId[nrow(d)], "\n", sep = "")
"""

LOCAL_REF = re.compile(
    r'(?:src|href|data-background-iframe|data-background-image)="((?!https?:|data:|mailto:|#|//)[^"]+)"'
)
PARENT_REF = re.compile(r'((?:src|href|data-background-iframe|data-background-image)=")\.\./')


def stage(stem: str, out: Path) -> None:
    """Copy the rendered deck into `out` under names rsconnect will actually bundle."""
    html_src = SRC / f"{stem}.html"
    files_src = SRC / f"{stem}_files"
    if not html_src.exists():
        sys.exit(f"{html_src} not found - render the deck first (--render)")
    if not (files_src / "libs" / "colored-particles" / "index.html").exists():
        sys.exit(f"{files_src}/libs/colored-particles is missing - the closing slide would be blank")

    html = html_src.read_text(encoding="utf-8")

    # Shared pictures from ../img (and anything else above the deck) go into the bundle.
    for ref in {r.split("?")[0] for r in LOCAL_REF.findall(html) if r.startswith("../")}:
        src_file = (SRC / ref.replace("%20", " ")).resolve()
        if not src_file.is_file():
            sys.exit(f"{ref} is referenced by the deck but does not exist")
        dest = out / ref[len("../"):].replace("%20", " ")
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_file, dest)
    html = PARENT_REF.sub(r"\1", html)

    html = html.replace(f"{stem}_files/", "index_files/")
    (out / "index.html").write_text(html, encoding="utf-8")
    shutil.copytree(files_src, out / "index_files")

    refs = {r.split("?")[0].replace("%20", " ") for r in LOCAL_REF.findall(html)}
    missing = sorted(r for r in refs if not (out / r).exists())
    if missing:
        sys.exit(f"bundle is incomplete, these are referenced but absent: {missing}")

    size = sum(f.stat().st_size for f in out.rglob("*") if f.is_file())
    print(f"staged {len(refs)} local references, {size / 1048576:.1f} MB")


def render(stem: str) -> None:
    env = {**os.environ, "R_LIBS": str(RENDER_LIB)}
    subprocess.run(["quarto", "render", f"{stem}.qmd"], cwd=SRC, env=env, check=True,
                   shell=(os.name == "nt"))
    particles = SRC.parent / "colored-particles"
    shutil.copytree(particles, SRC / f"{stem}_files" / "libs" / "colored-particles",
                    dirs_exist_ok=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("stem", help="deck stem: .01, .02 or .03")
    ap.add_argument("--render", action="store_true", help="re-render the deck first")
    ap.add_argument("--name", help="Connect Cloud content name (defaults to the record)")
    ap.add_argument("--title", help="Connect Cloud content title")
    args = ap.parse_args()

    # Either all three POSIT_CC_* are set, or none: then the account rsconnect saved is used.
    given = [v for v in ("POSIT_CC_CLIENT_ID", "POSIT_CC_CLIENT_SECRET", "POSIT_CC_ACCOUNT")
             if os.environ.get(v)]
    if given and len(given) < 3:
        sys.exit("set all of POSIT_CC_CLIENT_ID, POSIT_CC_CLIENT_SECRET, POSIT_CC_ACCOUNT, or none")

    record = json.loads(RECORD.read_text(encoding="utf-8")) if RECORD.exists() else {}
    entry = record.get(args.stem, {})
    d_name, d_title = DEFAULTS.get(args.stem, (f"iib-risk{args.stem.replace('.', '-')}", None))
    name = args.name or entry.get("name") or d_name
    title = args.title or entry.get("title") or d_title or name

    if args.render:
        render(args.stem)

    # rsconnect records "which content did this directory become" next to what it deployed.
    # Ours is a throwaway staging copy, so the record is kept here instead; without it every
    # deploy would create a new URL rather than updating the old one.
    records = HERE / "rsconnect-records" / name
    records.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / name
        out.mkdir()
        stage(args.stem, out)

        env = {**os.environ, "RSCONNECT_LIB": RLIB}
        script = Path(tmp) / "deploy.R"
        script.write_text(DEPLOY_R, encoding="utf-8")
        proc = subprocess.run(
            [RSCRIPT, "--vanilla", str(script), str(out), name, title, str(records)],
            env=env, text=True, encoding="utf-8", errors="replace", capture_output=True,
        )
        print(proc.stdout[-2000:] or proc.stderr[-2000:])
        if proc.returncode != 0:
            print(proc.stderr[-2000:])
            sys.exit("deployment failed")

        found = re.search(r"DEPLOY_ID=(\S+)", proc.stdout)
        if not found:
            sys.exit("deployment reported no content id")
        content_id = found.group(1)

    record[args.stem] = {
        "name": name,
        "title": title,
        "id": content_id,
        "url": f"https://{content_id}.share.connect.posit.cloud",
    }
    RECORD.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\n{args.stem} -> {record[args.stem]['url']}")


if __name__ == "__main__":
    main()
