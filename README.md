<img src="assets/icon.svg" width="64" height="64" alt="">

# T3 Code Pilot

A Windows desktop experiment built on [T3 Code](https://github.com/pingdotgg/t3code). Each project opens into a dashboard with a direct conversation, grouped topic threads and a shared plan. The orchestrator coordinates work across topics while you guide the project from one conversation.

## 0.1.29 · Review visibility and stalled work

- **Direct chat** shows the orchestrator’s final review after a topic reports back, including completed replies from providers that omit a final-answer marker. Open Orchestrator activity for tool calls and internal exchanges.
- **Reviewer handoffs** now recognize completion notifications from delegated reviewers. The topic can report the outcome to its parent even when the review finishes in a later turn.
- **Project status** distinguishes work in progress, pending review, human decisions, pauses, blockers and completion.
- **Recovery** checks local, single-device projects with approved work while the authenticated Pilot desktop is running. It checks again on launch and reconnect. After 90 seconds of inactivity, an eligible project can queue one request for the orchestrator to check progress. A stored command receipt prevents another request for the same approval and latest topic run.
- **Alerts** use your in-app and desktop notification preferences. Desktop delivery requires notification permission. Check the dashboard if a blocker remains.

The recovery request asks the orchestrator to verify results and delivery history. It grants no new permissions or approvals. It does not directly restart a worker. Paused queues, pending human decisions and uncertain deliveries prevent automatic recovery. Closing Pilot stops monitoring.

## Source

The [cumulative source patch](patches/t3code-0.1.29.patch) targets [T3 Code at 743e3e7](https://github.com/pingdotgg/t3code/commit/743e3e7556d90b76bda48043ecca6a5e45bcb4ad). From a fresh checkout of this repository, use a clean sibling source tree inside it as follows.

```sh
git clone https://github.com/pingdotgg/t3code.git t3code
git -C t3code checkout --detach 743e3e7556d90b76bda48043ecca6a5e45bcb4ad
git -C t3code apply --check ../patches/t3code-0.1.29.patch
git -C t3code apply ../patches/t3code-0.1.29.patch
```

Follow the upstream development instructions for toolchain setup. The [Windows packaging scripts](pilot/) expect built desktop and server outputs with the web client copied into the server distribution. The QA profile is separate from the installed Pilot profile. The installer backs up existing Pilot data while the app is closed and selects a versioned build.

This repository contains source changes and packaging tools. It excludes local profiles, project histories, provider credentials and compiled installers. See the [upstream license](patches/LICENSE).
