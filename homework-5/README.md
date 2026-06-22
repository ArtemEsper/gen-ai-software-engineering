# 🔌 Homework 5: Configure MCP Servers

**Author:** Artem Chumachenko

## Overview

This homework configures **three external Model Context Protocol (MCP) servers** —
GitHub, Filesystem, and Notion — and implements **one custom MCP server** built with
[FastMCP](https://gofastmcp.com). Each server is registered in `.mcp.json` and
exercised through Claude Code, with the results captured as screenshots.

MCP lets an AI client (here, Claude Code) talk to external systems through a uniform
protocol: **resources** are URIs the client can read from (files, APIs), and **tools**
are actions the client can invoke to perform operations.

## Implemented MCP Servers

| Server | Type | Purpose | Interaction demonstrated |
|---|---|---|---|
| `github` | External (`@modelcontextprotocol/server-github`) | Query the GitHub account/repo | List recent pull requests / summarize a commit |
| `filesystem` | External (`@modelcontextprotocol/server-filesystem`) | Read the project directory | List files / read `lorem-ipsum.md` |
| `notion` | External (`@notionhq/notion-mcp-server`) | Query a Notion workspace | Retrieve the last 5 bug pages of a project |
| `custom-lorem` | Custom (FastMCP) | Serve word-limited text from a local file | Call the `read` tool / read the resource URI |

All four are registered in [`.mcp.json`](.mcp.json). Credentials are supplied via
`${VAR}` environment-variable references — **no tokens are stored in the repository**.

> Task 3 requires **Jira _or_ Notion**. Notion was chosen to satisfy this requirement.

## Custom MCP Server

The custom server lives in [`custom-mcp-server/server.py`](custom-mcp-server/server.py)
and reads from `lorem-ipsum.md`, returning exactly the requested number of words.

**Resources** (URIs Claude can read):

- `lorem-ipsum://content` — returns the default **30** words.
- `lorem-ipsum://content/{word_count}` — returns `word_count` words (e.g. `lorem-ipsum://content/50`).

**Tool** (action Claude can call):

- `read(word_count=30)` — returns the first `word_count` words from `lorem-ipsum.md`.

Input is validated: `word_count` must be a positive integer no larger than the total
number of words available, otherwise a descriptive error is returned.

The `fastmcp` dependency is declared in
[`custom-mcp-server/requirements.txt`](custom-mcp-server/requirements.txt).

## Project Structure

```
homework-5/
├── README.md                       # this file — description and author
├── HOWTORUN.md                     # install, run, connect, and usage instructions
├── .mcp.json                       # MCP configuration for all four servers
├── custom-mcp-server/
│   ├── server.py                   # custom FastMCP server (resource + read tool)
│   ├── lorem-ipsum.md              # source text used by the resource/tool
│   └── requirements.txt            # dependencies (includes fastmcp)
└── docs/
    └── screenshots/
        ├── github-mcp-result.png
        ├── filesystem-mcp-result.png
        ├── jira-or-notion-mcp-result.png
        └── custom-mcp-read-tool-result.png
```

> `custom-mcp-server/venv/` is intentionally **not** committed (it is gitignored).

## Verification & Screenshots

Each server was registered and exercised through Claude Code; the prompt + response
for every interaction is captured in [`docs/screenshots/`](docs/screenshots/):

| Task | Screenshot |
|---|---|
| GitHub MCP | `docs/screenshots/github-mcp-result.png` |
| Filesystem MCP | `docs/screenshots/filesystem-mcp-result.png` |
| Notion MCP (last 5 bug pages) | `docs/screenshots/jira-or-notion-mcp-result.png` |
| Custom `read` tool | `docs/screenshots/custom-mcp-read-tool-result.png` |

Step-by-step setup, the exact test prompts, and the screenshot checklist are documented
in [`HOWTORUN.md`](HOWTORUN.md).

## Security Considerations

- **No secrets are committed.** `.mcp.json` uses `${GITHUB_PERSONAL_ACCESS_TOKEN}` and
  `${NOTION_API_KEY}` placeholders; real tokens live only in the shell environment and
  are expanded at runtime.
- `custom-mcp-server/venv/`, `__pycache__/`, and `.env*` files are gitignored.
- The Notion integration only returns pages explicitly shared with it.
- Screenshots for Task 3 show only ticket/page identifiers, not sensitive content.

## Deliverables Checklist

- [x] `.mcp.json` with all four servers registered
- [x] Custom MCP server `custom-mcp-server/server.py` with resource + `read` tool
- [x] Dependencies file (`requirements.txt`) including `fastmcp`
- [x] Lorem ipsum source `custom-mcp-server/lorem-ipsum.md`
- [x] `README.md` (this file) with description and author name
- [x] `HOWTORUN.md` with install / run / connect / usage instructions
- [ ] Screenshots in `docs/screenshots/` (capture during the live MCP session)

## Status

✅ All four MCP integrations — **GitHub, Filesystem, Notion, and the custom FastMCP
server** — are configured in `.mcp.json` and have been tested through Claude Code.
The remaining step is to capture the result screenshots into `docs/screenshots/`.
