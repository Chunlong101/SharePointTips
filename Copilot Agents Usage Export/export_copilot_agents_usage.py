#!/usr/bin/env python3
"""
Automate exporting the 3 tables (Users, Agents, Users & agents) from
Microsoft 365 admin center -> Reports -> Usage -> Microsoft 365 Copilot -> Agents
for the Past 30 days using Microsoft Edge and Playwright (Python, CPU-only).

Prerequisites:
    pip install playwright
    (Uses locally installed Microsoft Edge via channel="msedge"; no Chromium download needed.)

Usage:
    # 1. First-time interactive login (complete MFA once; session is persisted in --profile-dir):
    python export_copilot_agents_usage.py --login

    # 2. Subsequent runs (headless by default, reuses saved Edge profile):
    python export_copilot_agents_usage.py

    # 3. Optional flags:
    python export_copilot_agents_usage.py --headed --output-dir ./my_exports --profile-dir ./edge-profile
    python export_copilot_agents_usage.py --login-only

Note:
    UI automation against Microsoft 365 admin center is a customer-managed workaround
    and may require locator adjustments if Microsoft updates the portal UI.
"""

from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
import time
from pathlib import Path

from playwright.sync_api import (
    Error as PlaywrightError,
    Locator,
    Page,
    TimeoutError as PlaywrightTimeoutError,
    sync_playwright,
)

REPORT_URL = "https://admin.cloud.microsoft/?#/reportsUsage/CopilotDeclarativeAgentsV2"
TABS = ["Users", "Agents", "Users & agents"]
LOGIN_HOST_PATTERN = re.compile(r"login\.microsoftonline\.com|login\.live\.com", re.I)


def log(msg: str) -> None:
    ts = dt.datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)


def is_login_page(url: str) -> bool:
    return bool(LOGIN_HOST_PATTERN.search(url or ""))


def _is_visible_safe(locator: Locator) -> bool:
    try:
        return locator.first.is_visible()
    except PlaywrightError:
        return False


def _pick_account_tile(page: Page, account: str | None) -> Locator | None:
    """Select the target account tile on Entra ID's 'Pick an account' (#tilesHolder) screen."""
    containers = page.locator("#tilesHolder .tile-container").filter(
        has_not=page.locator("#otherTile")
    )
    count = containers.count()
    if count == 0:
        return None

    signed_in_fallback: Locator | None = None
    first_fallback: Locator | None = None

    for i in range(count):
        container = containers.nth(i)
        btn = container.locator('[role="button"][data-test-id], [role="button"]').first
        if not _is_visible_safe(btn):
            continue

        if first_fallback is None:
            first_fallback = btn

        try:
            test_id = (btn.get_attribute("data-test-id") or "").strip()
            text = container.inner_text() or ""
        except PlaywrightError:
            continue

        if account:
            needle = account.strip().lower()
            if needle == test_id.lower() or needle in text.lower():
                return btn
        elif signed_in_fallback is None and re.search(r"signed\s+in", text, re.I):
            signed_in_fallback = btn

    if account:
        return None
    return signed_in_fallback or first_fallback


def try_complete_silent_auth(page: Page, account: str | None = None, timeout_s: float = 20.0) -> bool:
    """
    Wait for silent SSO redirects and handle Entra ID's 'Pick an account' / 'Stay signed in?'
    prompts in non-interactive mode. Returns True if redirected off the login host.
    """
    deadline = time.monotonic() + timeout_s
    tile_clicked = False
    kmsi_clicked = False

    interactive_prompt = page.locator(
        "input[type='email'], input[name='loginfmt'], input[type='password'], "
        "#idDiv_SAOTCS_Proofs, #idTxtBx_SAOTCC_OTC, #idRichContext_DisplaySign"
    )

    while time.monotonic() < deadline:
        if not is_login_page(page.url):
            return True

        if _is_visible_safe(interactive_prompt):
            return False

        if not tile_clicked and _is_visible_safe(page.locator("#tilesHolder")):
            tile = _pick_account_tile(page, account)
            if tile is None:
                if account:
                    log(f"Account '{account}' not found on the 'Pick an account' screen.")
                return False
            log("Account picker detected; selecting signed-in account...")
            try:
                tile.click(timeout=5000)
                tile_clicked = True
            except PlaywrightError:
                pass
            page.wait_for_timeout(1000)
            continue

        if not kmsi_clicked and _is_visible_safe(page.locator("#kmsiTitle")):
            yes_btn = page.locator("#idSIButton9").first
            if _is_visible_safe(yes_btn):
                log("'Stay signed in?' prompt detected; clicking Yes...")
                try:
                    yes_btn.click(timeout=5000)
                    kmsi_clicked = True
                except PlaywrightError:
                    pass
                page.wait_for_timeout(1000)
                continue

        page.wait_for_timeout(500)

    return not is_login_page(page.url)


def wait_for_agents_report(page: Page, timeout_ms: int, fail_on_no_permission: bool = True) -> None:
    """Wait until the Agents usage report is loaded, with sidebar fallback."""
    target_tablist = page.locator('[role="tablist"]').filter(has_text="Users & agents").first
    no_perm_heading = page.get_by_text(
        re.compile(r"Switch to an account that has permission|doesn.?t have permission to view or manage", re.I)
    ).first
    deadline = time.monotonic() + (timeout_ms / 1000.0)
    fallback_attempted = False
    redirect_to_report_attempted = False
    no_perm_logged = False

    while time.monotonic() < deadline:
        if _is_visible_safe(target_tablist):
            return

        if not is_login_page(page.url) and _is_visible_safe(no_perm_heading):
            if fail_on_no_permission:
                raise PermissionError(
                    "Signed-in account does not have permission to view Microsoft 365 admin center. "
                    "Re-run with --login (or pass --account <admin@tenant> when multiple accounts exist)."
                )
            if not no_perm_logged:
                log(
                    "Current account lacks admin permission. Please click 'Switch to an account "
                    "that has permission' in the Edge window and sign in with your admin account..."
                )
                no_perm_logged = True
            page.wait_for_timeout(500)
            continue

        # After switching accounts, M365 admin center often lands on #/homepage instead of reportsUsage
        if (
            not redirect_to_report_attempted
            and "admin.cloud.microsoft" in page.url
            and "reportsUsage" not in page.url
            and not is_login_page(page.url)
            and ("homepage" in page.url.lower() or _is_visible_safe(page.locator("nav, [role='navigation']")))
        ):
            log(f"Admin center loaded at {page.url}; navigating to Copilot Agents report...")
            try:
                page.goto(REPORT_URL, wait_until="domcontentloaded", timeout=60000)
                redirect_to_report_attempted = True
            except PlaywrightError:
                pass
            page.wait_for_timeout(1000)
            continue

        # If redirected to general /reportsUsage without opening Agents, click via in-page nav
        if not fallback_attempted and "reportsUsage" in page.url and not is_login_page(page.url):
            copilot_menu = page.get_by_role("menuitem", name=re.compile(r"Microsoft 365 Copilot", re.I)).first
            if _is_visible_safe(copilot_menu):
                log("On general Usage page; expanding 'Microsoft 365 Copilot' -> 'Agents'...")
                try:
                    copilot_menu.click(timeout=5000)
                    agents_item = page.get_by_role("menuitem", name="Agents", exact=True).first
                    agents_item.wait_for(state="visible", timeout=5000)
                    agents_item.click(timeout=5000)
                    fallback_attempted = True
                except PlaywrightTimeoutError:
                    pass

        page.wait_for_timeout(500)

    raise PlaywrightTimeoutError(
        f"Timed out waiting for Copilot Agents report ('Users & agents' tab). Current URL: {page.url}"
    )


def ensure_past_30_days(page: Page) -> None:
    """Verify the Periods filter is set to Past 30 days; switch if needed."""
    period_btn = page.get_by_role("button", name=re.compile(r"Periods:", re.I)).first
    try:
        period_btn.wait_for(state="visible", timeout=15000)
    except PlaywrightTimeoutError:
        log("WARNING: 'Periods:' filter button not found; continuing with default period.")
        return

    btn_text = period_btn.inner_text()
    # Strip invisible BiDi / LRM characters (e.g. \u200e) before checking
    cleaned = re.sub(r"[\u200e\u200f\u202a-\u202e]", "", btn_text)
    if re.search(r"Past\s+30\s+days", cleaned, re.I):
        log(f"Period already set: {cleaned.strip()}")
        return

    log(f"Current period is '{cleaned.strip()}'; switching to 30 days...")
    period_btn.click()
    opt_30 = page.get_by_role("menuitemcheckbox", name=re.compile(r"30\s*days", re.I)).first
    opt_30.wait_for(state="visible", timeout=10000)
    opt_30.click()
    # Wait briefly for report data to reload
    page.wait_for_timeout(2000)
    log("Switched period to Past 30 days.")


def find_usage_export_button(usage_container: Locator) -> Locator | None:
    """Locate the Export button inside the Usage details container (not chart exports above)."""
    # Fluent UI buttons often include a Private Use Area icon glyph (e.g. \ue896) before "Export"
    export_pattern = re.compile(r"^\s*[\ue000-\uf8ff\s]*Export\s*$", re.I)
    candidates = [
        usage_container.locator("button, [role='menuitem']").filter(has_text=export_pattern),
        usage_container.locator("xpath=..").locator("button, [role='menuitem']").filter(
            has_text=export_pattern
        ),
    ]
    for loc in candidates:
        count = loc.count()
        for i in range(count):
            item = loc.nth(i)
            if item.is_visible():
                return item
    return None


def unique_dest_path(output_dir: Path, suggested_name: str, tab_name: str) -> Path:
    """Keep the exact suggested filename unless a collision occurs in output_dir."""
    dest = output_dir / suggested_name
    if not dest.exists():
        return dest
    safe_tab = re.sub(r"[^A-Za-z0-9]+", "_", tab_name).strip("_")
    return output_dir / f"{dest.stem}_{safe_tab}{dest.suffix}"


def export_tabs(page: Page, output_dir: Path, download_timeout_ms: int) -> tuple[list[Path], list[str]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    tablist = page.locator('[role="tablist"]').filter(has_text="Users & agents").first
    usage_container = tablist.locator("xpath=..")

    saved_files: list[Path] = []
    skipped_tabs: list[str] = []

    for tab_name in TABS:
        log(f"Selecting tab '{tab_name}'...")
        tab = tablist.get_by_role("tab", name=tab_name, exact=True)
        tab.wait_for(state="visible", timeout=15000)
        tab.click()

        # Wait until tab is marked selected
        deadline = time.monotonic() + 10.0
        while time.monotonic() < deadline:
            if tab.get_attribute("aria-selected") == "true":
                break
            page.wait_for_timeout(200)

        # Wait for either Export button or "No data available" to settle
        export_btn: Locator | None = None
        no_data = False
        settle_deadline = time.monotonic() + 12.0
        while time.monotonic() < settle_deadline:
            export_btn = find_usage_export_button(usage_container)
            if export_btn is not None:
                break
            panel_text = usage_container.inner_text()
            if "No data available" in panel_text:
                no_data = True
                # Give 1.5s extra in case content is still transitioning between tabs
                page.wait_for_timeout(1500)
                export_btn = find_usage_export_button(usage_container)
                if export_btn is None:
                    break
            page.wait_for_timeout(500)

        if export_btn is None:
            reason = "No data available" if no_data else "Export button not visible"
            log(f"SKIP '{tab_name}': {reason}.")
            skipped_tabs.append(f"{tab_name} ({reason})")
            continue

        log(f"Clicking Export for '{tab_name}'...")
        with page.expect_download(timeout=download_timeout_ms) as download_info:
            export_btn.click()

        download = download_info.value
        suggested = download.suggested_filename or f"{re.sub(r'[^A-Za-z0-9]+', '_', tab_name)}.csv"
        dest = unique_dest_path(output_dir, suggested, tab_name)
        download.save_as(str(dest))
        size = dest.stat().st_size if dest.exists() else 0
        log(f"SAVED '{tab_name}' -> {dest} ({size:,} bytes)")
        saved_files.append(dest)
        page.wait_for_timeout(1000)

    return saved_files, skipped_tabs


def parse_args() -> argparse.Namespace:
    default_out = Path("exports") / dt.date.today().strftime("%Y-%m-%d")
    parser = argparse.ArgumentParser(
        description="Export Microsoft 365 Copilot Agents usage tables (Users, Agents, Users & agents) for Past 30 days."
    )
    parser.add_argument(
        "--login",
        action="store_true",
        help="Open visible Edge window for interactive sign-in / MFA, then export.",
    )
    parser.add_argument(
        "--login-only",
        action="store_true",
        help="Open visible Edge window for interactive sign-in / MFA and exit once signed in.",
    )
    parser.add_argument(
        "--headed",
        action="store_true",
        help="Show browser window during normal export run (default is headless).",
    )
    parser.add_argument(
        "--profile-dir",
        type=Path,
        default=Path("edge-profile"),
        help="Persistent Edge user-data directory for reusing sign-in session (default: ./edge-profile).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=default_out,
        help="Directory to save exported CSV files (default: ./exports/YYYY-MM-DD).",
    )
    parser.add_argument(
        "--account",
        type=str,
        default=None,
        help="Optional account email/UPN to select if Microsoft's 'Pick an account' screen appears.",
    )
    parser.add_argument(
        "--login-timeout",
        type=int,
        default=300,
        help="Seconds to wait for manual login when --login/--login-only is used (default: 300).",
    )
    parser.add_argument(
        "--download-timeout",
        type=int,
        default=60,
        help="Seconds to wait for each CSV export download (default: 60).",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    interactive_login = args.login or args.login_only
    headless = False if (interactive_login or args.headed) else True

    profile_dir = args.profile_dir.resolve()
    output_dir = args.output_dir.resolve()
    profile_dir.mkdir(parents=True, exist_ok=True)

    log(f"Profile dir : {profile_dir}")
    log(f"Output dir  : {output_dir}")
    log(f"Mode        : {'interactive login' if interactive_login else ('headed' if not headless else 'headless')}")

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=str(profile_dir),
            channel="msedge",
            headless=headless,
            accept_downloads=True,
            viewport={"width": 1440, "height": 900},
        )
        try:
            page = context.pages[0] if context.pages else context.new_page()
            log(f"Navigating to {REPORT_URL}")
            page.goto(REPORT_URL, wait_until="domcontentloaded", timeout=60000)

            # Give redirect a moment to settle
            page.wait_for_timeout(3000)

            if is_login_page(page.url):
                if not interactive_login:
                    if not try_complete_silent_auth(page, account=args.account):
                        log(
                            "ERROR: Session expired or not signed in (redirected to Microsoft sign-in). "
                            "Run with --login to sign in interactively."
                        )
                        return 2
                    wait_for_agents_report(page, timeout_ms=60000)
                    log("Copilot Agents report loaded.")
                else:
                    log(
                        f"Please complete sign-in / MFA in the Edge window "
                        f"(waiting up to {args.login_timeout}s)..."
                    )
                    wait_for_agents_report(
                        page, timeout_ms=args.login_timeout * 1000, fail_on_no_permission=False
                    )
                    log("Sign-in confirmed and Copilot Agents report loaded.")
            else:
                if interactive_login:
                    log(f"Waiting for Copilot Agents report (up to {args.login_timeout}s)...")
                wait_for_agents_report(
                    page,
                    timeout_ms=args.login_timeout * 1000 if interactive_login else 60000,
                    fail_on_no_permission=not interactive_login,
                )
                log("Copilot Agents report loaded.")

            if args.login_only:
                log("Session saved to profile directory. Exiting (--login-only).")
                return 0

            ensure_past_30_days(page)
            saved_files, skipped_tabs = export_tabs(
                page, output_dir=output_dir, download_timeout_ms=args.download_timeout * 1000
            )

            log("=== Export Summary ===")
            log(f"Exported : {len(saved_files)} file(s)")
            for f in saved_files:
                log(f"  - {f}")
            if skipped_tabs:
                log(f"Skipped  : {len(skipped_tabs)} tab(s)")
                for s in skipped_tabs:
                    log(f"  - {s}")

            return 0
        finally:
            context.close()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except PermissionError as exc:
        log(f"ERROR: {exc}")
        sys.exit(2)
    except PlaywrightTimeoutError as exc:
        log(f"ERROR: {exc}")
        sys.exit(1)
    except KeyboardInterrupt:
        log("Cancelled by user.")
        sys.exit(130)
