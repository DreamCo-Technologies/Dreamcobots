"""Explicit local browser verification; requires Playwright and a browser. Run as a module."""

import argparse
import json
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from divisions.gaming_studio.world_college_sim import ORIENTATION


def main():
    from playwright.sync_api import sync_playwright

    parser = argparse.ArgumentParser(
        description="Verify the actual local Sim College dashboard using the full pinned occupation/equipment catalog."
    )
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument(
        "--chromium",
        type=Path,
        help="Optional installed Chromium executable; defaults to Playwright managed browser",
    )
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    token = secrets.token_hex(24)
    with socket.socket() as port_socket:
        port_socket.bind(("127.0.0.1", 0))
        port = port_socket.getsockname()[1]
    with tempfile.TemporaryDirectory() as td:
        server = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "buddy_os.server.sim_college_api",
                "--catalog",
                str(args.catalog.resolve()),
                "--asset-root",
                str(Path(td) / "pack"),
                "--port",
                str(port),
            ],
            env={**os.environ, "GAMETITAN_BUILD_TOKEN": token},
            cwd=root,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            for i in range(100):
                try:
                    urllib.request.urlopen(
                        f"http://127.0.0.1:{port}/", timeout=1
                    ).close()
                    break
                except OSError:
                    time.sleep(0.1)
            else:
                raise RuntimeError("server not ready")
            with sync_playwright() as p:
                browser = p.chromium.launch(
                    executable_path=str(args.chromium) if args.chromium else None
                )
                page = browser.new_page(
                    viewport={"width": 390, "height": 844}, accept_downloads=True
                )
                errors = []
                page.on("pageerror", lambda err: errors.append(str(err)))
                page.goto(f"http://127.0.0.1:{port}/")
                page.fill("#token", token)
                page.fill("#query", "49-3023.00")
                page.click("#find")
                page.get_by_role("button", name="49-3023.00", exact=False).click()
                for q in ORIENTATION:
                    page.get_by_role("button", name=q["correct"], exact=True).click()
                page.get_by_role(
                    "button", name="Start practical lab", exact=True
                ).click()
                authored = next(
                    x
                    for x in json.loads(
                        (root / "website/data/skill-sims.json").read_text()
                    )["sims"]
                    if x["id"] == "replace-engine-air-filter"
                )
                for step in authored["steps"]:
                    for tool in step.get("uses", []):
                        page.get_by_role(
                            "button", name="Tool: " + tool, exact=True
                        ).click()
                        page.wait_for_function(
                            "document.querySelector('#status').textContent==='Ready'"
                        )
                    page.get_by_role("button", name=step["do"], exact=True).click()
                    page.wait_for_function(
                        "document.querySelector('#status').textContent==='Ready'"
                    )
                page.get_by_role("button", name="Simulated work shift").click()
                page.get_by_text("virtual wallet: $620.00", exact=False).wait_for()
                page.click("#receipt")
                page.wait_for_function(
                    "document.querySelector('#evidence').textContent.includes('review_pending_not_training_approved')"
                )
                page.click("#occupationGaps")
                page.get_by_text("1847 reference records", exact=False).wait_for()
                page.click("#toolGaps")
                page.get_by_text("27517 reference records", exact=False).wait_for()
                page.click("#physicalGaps")
                page.get_by_text("18609 reference records", exact=False).wait_for()
                page.fill("#equipmentSearch", "torque wrench")
                page.click("#physicalGaps")
                page.get_by_text("8 reference records", exact=False).wait_for()
                page.fill("#jurisdiction", "WI")
                page.click("#loadLaws")
                page.get_by_text("Campus intersection", exact=False).click()
                page.get_by_role(
                    "button", name="Proceed without stopping", exact=True
                ).click()
                page.wait_for_function(
                    "document.querySelector('#lawResult').textContent.includes('pause_and_review')"
                )
                page.fill("#npcId", "alex")
                page.fill("#npcName", "Alex")
                page.locator("#npc-sociability").fill("100")
                page.click("#createNpc")
                page.wait_for_function(
                    "document.querySelector('#npcResult').textContent.includes('Alex')"
                )
                page.fill("#npcId", "sam")
                page.fill("#npcName", "Sam")
                page.locator("#npc-sociability").fill("5")
                page.click("#createNpc")
                page.wait_for_function(
                    "document.querySelector('#npcResult').textContent.includes('Sam')"
                )
                page.fill("#npcPeer", "alex")
                page.click("#tickNpc")
                page.wait_for_function(
                    "document.querySelector('#npcResult').textContent.includes('selected_action')"
                )
                page.select_option("#npcSocialAction", "help")
                page.click("#interactNpc")
                page.wait_for_function(
                    "document.querySelector('#npcResult').textContent.includes('trust_after')"
                )
                page.click("#generate")
                page.get_by_text("125 original props", exact=True).wait_for()
                with page.expect_download() as download:
                    page.click("#zip")
                assert download.value.suggested_filename == "dreamco-creator-props.zip"
                assert not errors, errors
                print(
                    "Browser: mobile viewport, full reference catalog, orientation, authored lab, virtual earnings, receipt, equipment search, law consequences, NPC traits/interaction and verified ZIP passed"
                )
                browser.close()
        finally:
            server.terminate()
            try:
                server.wait(timeout=20)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()


if __name__ == "__main__":
    main()
