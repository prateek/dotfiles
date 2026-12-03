# Slack Conventions (agent-slack CLI)

<!-- Generated file: composed at chezmoi apply by the agent-slack-doc script.
     Edit the base in home/.chezmoitemplates/agent-slack-base.md; the internal map
     is appended from the work overlay (docs/adr/0039-work-overlay-in-work-repo.md). -->

## Purpose

Playbook for all Slack read/search/send tasks, driven by the `agent-slack` CLI
on `PATH`, not a subagent. It installs through mise as `npm:agent-slack`; the
bundled `agent-slack` skill owns the full command map and flags.

## When to use

- Reading or searching Slack history (threads, channels, files, unreads).
- Posting updates, review requests, or coordination messages (only on explicit request).
- Resolving channel/user routing questions (where to post, who to cc).

## Defaults

- Use the `agent-slack` CLI for every Slack interaction. Invoke it directly
  (`agent-slack ...`); it is a CLI, not a subagent.
- **Workspace is explicit.** Several workspaces are configured and the one you want
  is usually not the default, so pass `--workspace <workspace>` on every command
  except `auth whoami` (the exact workspace name is in the internal map below).
  `agent-slack auth whoami` lists configured workspaces;
  `agent-slack auth test --workspace <ws>` confirms identity.
- **Read first.** `search`, `message get`/`list`, `channel list`, `user list`/`get`,
  `unreads`, `later list`, and `canvas get` are safe to run freely.
- **Writes need an explicit ask.** `message send`/`edit`/`delete`/`react`,
  `channel` create/invite, and `later`/`workflow` mutations require a clear request
  and a confirmed channel + audience. Prefer `message draft` to stage a send first.
- Don't guess channel or user IDs; resolve them (`channel list`, `user get`).
- Private channels (lock icon): keep messaging need-to-know.

## Workflow

### 1) Confirm workspace + resolve the target

```sh
agent-slack auth whoami                                   # list configured workspaces
agent-slack channel list --workspace <workspace>       # your channels (resolve IDs/names)
agent-slack user get --workspace <workspace> @handle   # resolve a person
```

### 2) Read / search

```sh
agent-slack search messages "query" --workspace <workspace> --limit 20 --resolve-users
agent-slack message get  --workspace <workspace> "SLACK_URL" --resolve-users
agent-slack message list --workspace <workspace> "#channel" --thread-ts <ts> --resolve-users
agent-slack unreads --workspace <workspace>
```

### 3) Send (only when asked)

```sh
agent-slack message draft --workspace <workspace> "#channel" "text"      # native rich editor
agent-slack message send  --workspace <workspace> "#channel" "text" --thread-ts <ts>
agent-slack message send  --workspace <workspace> "#channel" "fallback text" --blocks <file>
```

**Compose natively. Do not `pbcopy` a hand-assembled draft for manual pasting.**
`agent-slack message draft` opens a rich Slack-like editor (correct rich text,
mentions, emoji, lists) that you review and send from. Prefer it for anything
non-trivial, then `message send` once approved. Use `--attach <path>` to upload a
file. Reserve clipboard or manual paste for when agent-slack genuinely cannot
reach the target.

**Write Slack's format, never CommonMark.** agent-slack converts only bullet and
numbered lists to rich text. Any other `message send` or `message edit` text goes
out as a plain mrkdwn string (agent-slack 0.10.2): `<@USERID>`, `<#CHANNELID>`, and
`<url|label>` pass through, `&`, `<`, and `>` elsewhere are escaped, and Markdown
such as `[label](url)` or `**bold**` is not converted. So either write mrkdwn
(`*bold*`, `_italic_`, `<url|label>`, `<@USERID>`), or, for anything with mentions
or links, send a native `rich_text` block with `--blocks <file>` and keep a mrkdwn
version as the text fallback:

```json
[{"type": "rich_text", "elements": [{"type": "rich_text_section", "elements": [
  {"type": "user", "user_id": "USERID"},
  {"type": "text", "text": " "},
  {"type": "link", "url": "https://github.com/ORG/REPO/pull/N", "text": "PR title"},
  {"type": "text", "text": " - one-line note\n\n"},
  {"type": "text", "text": "via Prateek's agent (agent-slack)", "style": {"italic": true}}
]}]}]
```

**Verify every post.** Read it back with
`message get --workspace <workspace> "SLACK_URL" --resolve-users` and check it
against what you meant to send: every mention appears under `referenced_users`
with the right name, links carry their labels, no `#<digits>` vanished, and the
footer appears once. A clean `content` field proves little, because the read-back
converts stored mrkdwn back into Markdown either way. The request to send covers
`message edit` calls that repair rendering without changing the wording; a wording
change needs a new ask. When Prateek sent the message himself from
`message draft`, report the damage instead of editing.

### 4) Attribution

Append the footer exactly once, as the final line of every message you composed,
separated by a blank line:

```md
_via Prateek's agent (<tool-or-skill>)_
```

In a `rich_text` block, make it a `text` element with `"style": {"italic": true}`.
The wording matches the GitHub footer in [git.md](git.md), but without its `---`
rule, its HTML marker, or backticks around the tool name: inline code inside the
italics reads back mangled (`` __`agent-slack`__ ``). Skip the footer only when
Prateek dictates the exact message text verbatim.

### 5) Review requests

Phrasing varies by channel, so before posting a review request, or any post in a
channel with an established format, read the target channel's recent history and
match how people there write it. For a thread reply, read that thread
(`--thread-ts <ts>`) instead.

```sh
agent-slack message list --workspace <workspace> "#channel" --limit 100 --max-body-chars 400
```

Copy the structure, not just the tone: the order of mentions, link, and note, how
the link is labelled, whether anyone uses a greeting or "PTAL", and whether posts
cite a tracker story. Prateek's own earlier posts in the channel are the closest
model. When the history shows no clear pattern, post the PR link with a one-line
description and @mention the reviewer(s).

Resolve each reviewer to a user ID with `user get` and mention them as a `user`
element (or `<@USERID>` in mrkdwn). When a first name matches several people, use
`user list` and prefer the one who posts in that channel; if that still leaves more
than one, ask Prateek.

The workspace's review host, tracker, and channel routing are in the internal map
below, which renders when the work overlay is enabled.

## Notes / limitations

- **A bare `#<digits>` is stripped from sent text**, even inside a `<url|label>`
  label (agent-slack 0.10.2). Write `<https://github.com/ORG/REPO/pull/N|PR N>`, and
  rewrite any `#N` in a PR title as `PR N`.
- Auth subcommands are `auth whoami` and `auth test` (there is no `auth status`).
- JSON shape varies by command (`channels` vs `conversations`; search returns
  `messages[]` with `channel_id`/`content`); filter defensively.

## Validation checklist

- `--workspace <workspace>` passed on every non-`whoami` call.
- Channel/user IDs resolved, not guessed.
- Correct channel for the audience and sensitivity (private = need-to-know).
- For sends: explicit user request, confirmed target, drafted and reviewed first.
- Sent text is Slack mrkdwn or a `rich_text` block, never CommonMark.
- Review requests and other posts in channels with an established format match the
  channel's (or thread's) recent history.
- Every post was read back with `message get --resolve-users`: mentions resolve,
  links are labelled, no `#<digits>` was dropped.
- Messages you composed carry the attribution footer, once, as the final line.
