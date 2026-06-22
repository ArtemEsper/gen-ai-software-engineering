# HOWTORUN — Homework 5: MCP Servers

## Prerequisites

| Requirement | Version used | Notes |
|---|---|---|
| Python | 3.10+ | `/opt/homebrew/bin/python3.10` on this machine |
| Node.js | 23.x | Required for `npx`-based MCP servers |
| npm / npx | 11.x | Bundled with Node.js |
| Claude Code CLI | latest | MCP client used for all interactions |

---

## 1. Install Custom Server Dependencies

```bash
cd homework-5/custom-mcp-server
/opt/homebrew/bin/python3.10 -m venv venv
venv/bin/pip install --upgrade pip
venv/bin/pip install -r requirements.txt
```

Verify fastmcp is installed:

```bash
venv/bin/pip show fastmcp
# Name: fastmcp
# Version: 3.4.2
```

---

## 2. Run the Custom Server Manually

The server communicates over stdio (required by the MCP protocol). Running it
directly is useful to confirm it starts without errors:

```bash
cd homework-5/custom-mcp-server
venv/bin/python3 server.py
# Server will block waiting for MCP JSON-RPC messages — Ctrl-C to stop.
```

To smoke-test the word-limiting logic without a running MCP client:

```bash
cd homework-5/custom-mcp-server
venv/bin/python3 - <<'EOF'
import server
print(server.read(10))          # 10 words
print(server.read())            # default 30 words
print(server.lorem_content_default())  # resource default, 30 words
print(server.lorem_content(5))         # resource parameterised, 5 words
EOF
```

---

## 3. Configure Claude Code MCP via .mcp.json

`.mcp.json` is located at `homework-5/.mcp.json`.

**Claude Code resolves `.mcp.json` from the workspace root**, so open Claude Code
in the `homework-5/` directory (not the repo root):

```bash
cd homework-5
claude .
```

Claude Code will automatically detect `.mcp.json` and start all four servers.
Confirm they are loaded with:

```
/mcp
```

You should see four servers listed: `custom-lorem`, `filesystem`, `github`, `notion`.

Alternatively, register the servers from the repo root using the CLI:

```bash
claude mcp add-from-config homework-5/.mcp.json
```

---

## 4. Required Environment Variables

Set these in your shell **before** launching Claude Code:

```bash
export GITHUB_PERSONAL_ACCESS_TOKEN="ghp_..."   # GitHub PAT with repo scope
export NOTION_API_KEY="ntn_..."                  # Notion internal integration token
```

Claude Code expands `${VAR}` references in `.mcp.json` env blocks from the
current shell environment. The tokens are never written to disk. The `notion`
server's env block maps `NOTION_TOKEN` (the variable the server reads) from your
shell's `${NOTION_API_KEY}`, so only `NOTION_API_KEY` needs to be exported.

To persist across sessions, add the exports to `~/.zshrc` (or `~/.zprofile`).

---

## 5. Notion Setup

1. Go to [https://www.notion.so/profile/integrations](https://www.notion.so/profile/integrations)
   and create a new **internal** integration.
2. Copy the **Internal Integration Token** (starts with `ntn_`).
3. In any Notion page or database you want to query: click the three-dot menu,
   choose **Connect to integration**, and select your integration.
   Alternatively, go to the Integration's **Access** tab and add pages there.
4. Set `NOTION_API_KEY` in your shell (see section 4 above).

The `@notionhq/notion-mcp-server` will only return content from pages explicitly
shared with your integration.

---

## 6. Test Prompts

Use these exact prompts in Claude Code after all servers are running to generate
the required screenshots.

### custom-lorem (Task 4)

```
Use the read tool to return exactly 10 words from lorem-ipsum.
```

```
Read the resource at lorem-ipsum://content and show me the result.
```

```
Read the resource at lorem-ipsum://content/50 and count the words.
```

### filesystem (Task 2)

```
List all files in the current directory using the filesystem server.
```

```
Read the file custom-mcp-server/lorem-ipsum.md using the filesystem server.
```

### github (Task 1)

```
Using the GitHub MCP server, list the last 3 pull requests in the
ArtemEsper/gen-ai-software-engineering repository.
```

```
Summarize the most recent commit on the main branch of
ArtemEsper/gen-ai-software-engineering.
```

### notion (Task 3)

```
Give me the last 5 bug pages in my project using the Notion MCP server.
```

---

## 7. Screenshot Checklist

Save screenshots to `docs/screenshots/` and name them exactly as listed:

- [ ] `github-mcp-result.png` — GitHub MCP response (PR list or commit summary)
- [ ] `filesystem-mcp-result.png` — Filesystem MCP response (file list or read)
- [ ] `jira-or-notion-mcp-result.png` — Notion MCP response (last 5 bug pages)
- [ ] `custom-mcp-read-tool-result.png` — custom-lorem `read` tool response

Each screenshot should show both the prompt sent to Claude and the MCP tool
result returned.

---

## 8. Security Note

No secrets are committed to this repository.

- `.mcp.json` uses `${VAR}` placeholders; real tokens live only in the shell
  environment.
- `custom-mcp-server/venv/` is gitignored.
- Do not add `.env` files containing real credentials to version control.
