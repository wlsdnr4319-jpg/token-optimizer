# token-optimizer

[한국어](README.md)

A Claude Code plugin that finds where your tokens go and cuts the biggest source of waste.

## Why

Claude Code resends the whole conversation (the context) on every request and keeps it in a cache to lower the cost. When you message a large session after its 1-hour cache has expired, the entire context has to be written to the cache again. This plugin tells you at that moment, and lets you carry on with your work after emptying the context.

## Install

You need Python 3.8 or later, with no extra packages. On Windows you also need [Git for Windows](https://git-scm.com/downloads/win).

In Claude Code, run:

```
/plugin marketplace add wlsdnr4319-jpg/token-optimizer
/plugin install token-optimizer@token-optimizer
```

Then restart Claude Code.

## Features

### 1. Handoff after a long break (automatic)

If the last response was over an hour ago and the context is 50,000 tokens or more, your first message is stopped once and you see the estimated cost.

- Type `/clear`, then "continue": the context is emptied, and only the blocked message, your last request and the last answer are handed over.
- Send the same message again: you carry on with the full context.

### 2. Wrap up a task

```
/token-optimizer:wrap
```

Use it when a task is done or the conversation has grown long. It saves a short note with the goal, decisions and reasons, changed files and next steps. Type `/clear`, then "continue", to carry on in a fresh context. The note goes once to the next session you open in the same project, and is dropped after 7 days.

### 3. Waste report

```
/token-optimizer:report
```

Shows total cost and cost by context size, restarts after cache expiry, tools that added a lot of context, repeated reads of the same file, and unused MCP servers and plugins, then suggests fixes. It also works out an auto-compact window (`autoCompactWindow`) that suits your own history. It never changes your settings on its own.

### 4. Before and after comparison

Clone the repository and pass a cutoff time to compare counts and cost per 1,000 responses.

```
python compare.py 2026-12-22T14:00
```

## Language

Output is Korean when your system language is Korean, and English otherwise. To choose, add this to `~/.claude/settings.json`, with `ko` or `en`:

```json
{ "env": { "TOKEN_OPTIMIZER_LANG": "en" } }
```

## Privacy

- All analysis runs on your computer, and the scripts make no network connections. Claude reads the output of `/token-optimizer:report` to summarize it.
- For the handoff, the blocked message and part of the last exchange are saved in the plugin data folder (`~/.claude/plugins/data/`). Notes from `/token-optimizer:wrap` are saved there too. They are deleted once handed to the new session.
- Your transcripts are never edited or deleted.

## Limits

- Costs are estimates at API prices, not what a subscription actually bills.
- The price table (`pricing.py`) is maintained by hand. Models missing from it are left out of the cost, with a warning.
- The automatic handoff covers only the last exchange. Long text is truncated and images are not carried over. To carry older decisions, run `/token-optimizer:wrap` before you take a break.
- A work note holds up to 3,000 characters, one per project. The new session knows nothing beyond the note.
- It assumes the 1-hour cache. Where the 5-minute cache is used, the cache expires sooner.

## Test

```
python hooks/try_guard.py
python context.py
```

## License

MIT
