# Freegame Claims architecture

## Product scope

Freegame Claims is a local CLI for collecting limited-time, free-to-keep game
offers on the user's own account. It targets Epic Games Store's weekly giveaways
and Steam promotions that grant a lasting library entitlement at zero cost.
Free weekends, demos, trials, permanently free-to-play titles, and offers that
require payment or a subscription are outside scope. Region and account
eligibility follow the store's decision.

The intended workflow is to discover eligible offers, present a preview, and
either open the official offer page for a manual claim or perform a claim
through a platform-authorized integration the user has enabled. Automatic
claiming is a per-store capability gated on platform permission. The current
scaffold validates local configuration and reports store operations as
unavailable.

## Modules

| Module | Role | Status |
| --- | --- | --- |
| `cli.py` and `__main__.py` | Parse commands, display results, and expose the installed and Python module entry points. | Implemented |
| `config.py` | Validate the allowlisted TOML schema for store selection. | Implemented |
| `stores/__init__.py` and `stores/base.py` | Register Epic and Steam and expose offline placeholders for discovery and claiming. | Stubs |
| `offers.py` and `workflow.py` | Normalize offer data, apply eligibility checks, and coordinate preview, manual handoff, or authorized claims. | Implemented (Epic scan) |
| `stores/epic.py` and `stores/steam.py` | Adapt approved discovery sources and any authorized claim mechanism. Each adapter declares its supported capabilities. | Epic read-only discovery implemented; Steam stub |
| `browser.py` and `state.py` | Hand off to an official browser page and track sanitized claim outcomes locally. | Planned |

## Browser sign-in

1. For manual handoff, the CLI opens a verified official HTTPS offer URL in
   the user's browser. The user signs in on the store's own page, completes
   MFA or Steam Guard and any other prompts, and clicks the final claim
   control themselves. The browser owns the session.
2. If a store later authorizes a delegated integration, it uses the store's
   documented browser authorization flow. The user signs in and consents there.
   The CLI receives only the scoped authorization required by the supported
   flow, holds it in memory, and asks the user to authorize again when it
   expires. Expired access, account mismatch, or any challenge stops the run.
3. The CLI never requests, reads, or stores account passwords or MFA codes.
   TOML, arguments, environment variables, logs, and claim history carry no
   credentials. The CLI leaves browser cookies and profiles under browser
   control and keeps session tokens out of disk storage and diagnostics.

## Claim safety and reliability

- Identify offers by store and the redeemable offer or package ID. Include the
  official URL, title, claim window in UTC, price, and entitlement type. Treat
  missing or ambiguous eligibility as a reason to skip automated action.
- Default to preview. Before any authorized claim, verify the offer is still
  active, grants a lasting entitlement, is eligible for the selected account,
  and has a zero final total. Stop for payment details, a new agreement,
  age or region restrictions, or a human verification prompt.
- Check account ownership before applying. Use a single writer per local
  account and store, and record a sanitized result keyed by account and offer.
  Confirm the entitlement through the authorized integration before reporting
  success. After a timeout or interrupted run, reconcile ownership before
  retrying so a duplicate run cannot blindly resubmit a claim.
- Respect published limits for approved discovery sources. Honor retry guidance
  and stop on access denials. Keep logs local and limited to offer identifiers
  and outcomes.

## Platform terms

- **Steam.** Section 4.C of the Steam Subscriber Agreement broadly prohibits
  automated interaction with Steam Content and Services. Until Valve expressly
  permits the proposed integration, use a permitted external promotion source
  and hand off to Steam for the user to claim the offer manually. [Steam Subscriber Agreement, section 4](https://store.steampowered.com/subscriber_agreement/#4)
- **Epic Games Store.** Review the Store EULA, applicable website terms, and
  any integration-specific rules before enabling live discovery or claims.
  Require a documented, permitted mechanism for the specific operation. The
  official free games page provides a destination for manual claims. [Epic Games Store EULA](https://legal.epicgames.com/store/eula) · [Epic Games Store Free Games](https://store.epicgames.com/en-US/free-games)

Maintain a record of the permission and supported interface for each live
capability. Keep an adapter in manual mode if its permission is missing or
unclear. Leave challenges and storefront restrictions in the user's browser,
under the store's control.

## Phased roadmap

1. **Offline scaffold.** Ship the CLI, config validation, and explicit Epic
   and Steam stubs.
2. **Read-only discovery.** Start with offline fixtures, then add permitted
   sources. Normalize offers and test expiration, final price, duplicate
   packages, and free-to-keep classification.
3. **Manual browser claims.** Show eligible offer links, let users open the
   store in their browser, and let them record the outcome locally.
4. **Authorized automatic claims.** For each expressly permitted store, add
   delegated browser sign-in and opt-in claims. Verify account binding,
   zero-cost checks, ownership confirmation, interruption recovery, and
   concurrent invocation before enabling the capability.
5. **Scheduling.** Add local reminders for eligible offers. Consider scheduled
   claims only for authorized integrations that explicitly support unattended
   use. Fall back to reminders when authorization expires.
