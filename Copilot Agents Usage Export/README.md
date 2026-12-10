# Copilot Agents Usage Report Exporter

A lightweight, standalone Python + Playwright script that automates exporting the three detail tables (**Users**, **Agents**, and **Users & agents**) from the Microsoft 365 admin center **Microsoft 365 Copilot Agents** usage report for the **Past 30 days**.

## Background

The Microsoft 365 admin center provides a dedicated **Agents** usage report under **Reports > Usage > Microsoft 365 Copilot > Agents**, containing three tables under **Usage details**:

- **Users**
- **Agents**
- **Users & agents**

Currently, there is no public Microsoft Graph API or PowerShell cmdlet that directly exports these three tables. This script provides a repeatable, CPU-only workaround to automate the manual **Export** workflow in the portal without requiring an AI agent.

## Technical Approach

- **Runtime**: Standalone Python script using [Playwright](https://playwright.dev/python/) (`playwright.sync_api`).
- **Browser**: Uses locally installed **Microsoft Edge** (`channel="msedge"`), so no separate Chromium binary download is required.
- **Authentication & MFA**: Uses a persistent Edge user-data directory (`--profile-dir`). You sign in interactively once (`--login`) to complete MFA/Conditional Access; subsequent headless runs reuse the saved session and automatically handle silent SSO redirects, Microsoft's **"Pick an account"** screen (`--account`), and **"Stay signed in?"** prompts.
- **Deterministic Navigation & Export**:
  - Navigates directly to `https://admin.cloud.microsoft/?#/reportsUsage/CopilotDeclarativeAgentsV2` (with automatic fallback via **Microsoft 365 Copilot > Agents** if redirected to the general Usage page, and automatic re-navigation if switching accounts lands on `#/homepage`).
  - Verifies the **Periods** filter is set to **Past 30 days** (switching automatically if needed).
  - Iterates through the **Users**, **Agents**, and **Users & agents** tabs, clicks **Export** inside the **Usage details** section, and saves each downloaded CSV as-is.
  - Gracefully skips tabs that display `No data available` (where the portal hides the **Export** button).

## Prerequisites

- Windows with **Microsoft Edge** installed
- **Python 3.10+**
- **Playwright for Python**:

```powershell
pip install playwright
```

- A Microsoft 365 account with permission to view and export **Reports > Usage > Microsoft 365 Copilot > Agents** (English portal UI).

## Usage

### 1. First-Time Setup (Interactive Login)

Run with `--login` to open a visible Edge window, complete sign-in / MFA, and run the export once the report loads:

```powershell
python export_copilot_agents_usage.py --login
```

> **Important:** When Microsoft displays **"Stay signed in?"**, click **Yes**. Selecting **No** issues session-only cookies that are cleared as soon as Edge closes, which will cause subsequent headless runs to fail with exit code `2`.

To save the login session without exporting immediately:

```powershell
python export_copilot_agents_usage.py --login-only
```

### 2. Subsequent Runs (Headless)

Once the session is saved in `./edge-profile`, run without flags to execute headlessly:

```powershell
python export_copilot_agents_usage.py
```

If your Windows machine has multiple Microsoft / Windows SSO accounts, pass `--account` so headless mode selects the right admin account on the **"Pick an account"** screen:

```powershell
python export_copilot_agents_usage.py --account admin@contoso.onmicrosoft.com
```

By default, exported CSV files are saved to `./exports/YYYY-MM-DD/` using the original filenames provided by the portal (a tab suffix is appended only if two exports share the same filename).

### 3. Optional Parameters

| Flag | Default | Description |
| --- | --- | --- |
| `--login` | Off | Open visible Edge for interactive sign-in/MFA, then export |
| `--login-only` | Off | Open visible Edge for interactive sign-in/MFA and exit |
| `--headed` | Off | Show the browser window during a normal run |
| `--profile-dir` | `./edge-profile` | Persistent Edge profile directory for session reuse |
| `--output-dir` | `./exports/YYYY-MM-DD` | Target directory for exported CSV files |
| `--account` | None | Optional email/UPN to pick if the Microsoft account picker appears in headless mode |
| `--login-timeout` | `300` | Seconds to wait for manual sign-in (`--login` / `--login-only`) |
| `--download-timeout` | `60` | Seconds to wait for each CSV download |

Example with custom directories:

```powershell
python export_copilot_agents_usage.py --output-dir C:\Reports\CopilotAgents --profile-dir C:\Reports\edge-profile
```

### 4. Exit Codes

- `0`: Completed successfully (check console output for any tabs skipped due to no data).
- `1`: Timeout or unexpected Playwright error.
- `2`: Session expired, not signed in, or active account lacks admin permission — re-run with `--login` (and pass `--account` if multiple accounts exist).

## Troubleshooting

- **`Session expired` immediately after `--login`**: Confirm you clicked **Yes** on the **"Stay signed in?"** prompt, and verify your tenant's Entra ID settings allow persistent browser sessions (KMSI / Conditional Access).
- **Wrong account selected / `doesn't have permission`**: On Windows machines with multiple Microsoft accounts, pass `--account <admin@tenant>` in headless mode so the script picks your admin account on the **"Pick an account"** screen.
- **All tabs skipped with `No data available`**: Expected when the tenant has no Copilot Agents activity in the past 30 days (the portal hides the **Export** button). Run with `--headed` if you want to visually verify what the portal renders.

## Important Notes

- **Support boundary**: Browser UI automation against the Microsoft 365 admin center is a customer-managed workaround rather than a supported Microsoft API contract. Portal UI updates may require adjusting selectors in `export_copilot_agents_usage.py`.
- **Security**: Protect the `--profile-dir` folder, as it stores authenticated browser session cookies. Prefer storing `--profile-dir` outside any Git repository (never commit `edge-profile/`).
- **Scheduling**: You can schedule headless runs with Windows Task Scheduler, but periodic re-authentication (`--login`) will be needed whenever your tenant's Conditional Access / token lifetime policies expire the browser session.
