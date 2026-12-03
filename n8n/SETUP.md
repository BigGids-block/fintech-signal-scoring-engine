# Run the engine inside your n8n setup

```
 Google Sheet ──► n8n (8am daily) ──► Signal Engine API ──► n8n ──┬─► "ranked" tab in the Sheet
 accounts                               POST /score              └─► Telegram: today's hot fintechs
 signals
 outreach_history
```

n8n moves the data around on a schedule. The Python engine does the maths. They talk over HTTP inside Docker, so the engine never has to be exposed to the internet.

## What each step changes

None of these steps stop, recreate or delete your n8n container or its `n8n_data` volume.

| Step | What it changes |
|---|---|
| 1 | Builds a new image called `signal-engine` |
| 2 | Creates a new Docker network called `gtm` |
| 3 | Plugs your **running** n8n container into that network. Nothing restarts, and n8n still works exactly as before on port 5680 and your Cloudflare tunnel |
| 4 | Starts the engine as its own container, reachable only from this computer and from n8n |

Run them one at a time from inside the `signal-scoring-engine` folder.

### 1. Build the engine
```bash
docker build -t signal-engine .
```

### 2. Create a shared network
```bash
docker network create gtm
```

### 3. Connect your existing n8n container to it
```bash
docker ps --format "{{.Names}}  {{.Ports}}"     # find your n8n container's name (the one on 5680)
docker network connect gtm <your-n8n-container-name>
```

### 4. Start the engine
```bash
docker run -d --name signal-engine --network gtm -p 127.0.0.1:8088:8088 --restart unless-stopped signal-engine
```
Check it in your browser: http://localhost:8088/health should show `{"ok": true}`. http://localhost:8088/demo shows the full demo scoring as JSON.

Inside n8n, the engine's address is **`http://signal-engine:8088`**. The workflows already use it.

## Workflow A: demo (5 minutes, no Google Sheets)

1. In n8n, go to **Workflows → Import from file** and choose `fintech-signal-scoring-demo.json`.
2. Open the **Telegram** node, pick your Telegram credential (the one from Project 002), and paste your chat ID.
3. Click **Execute workflow**. You get a Telegram message with today's top 5 fintech accounts and the reason each one scored high.

## Workflow B: daily, from Google Sheets

1. Create a Google Sheet with 4 tabs: `accounts`, `signals`, `outreach_history`, `ranked`.
2. Import the matching CSVs from `data/demo/` into the first three tabs (**File → Import → Insert new sheet**, then rename each tab).
3. In the `ranked` tab, type this header row:
   `rank, company, segment, hq, tier, priority_score, expected_reply_rate, why, scored_on`
4. Import `fintech-signal-scoring-daily.json`.
5. Paste your Sheet ID (the long code in the Sheet's URL between `/d/` and `/edit`) into all five Google Sheets nodes, and select your Google credential.
6. Set your Telegram credential and chat ID, then click **Execute workflow** to test.
7. Turn the workflow on (**Active**). It runs every day at 8am Lagos time.

To use real data, replace the rows in the three input tabs. The workflow stays the same.

## Optional: lock the API with a token
```bash
docker rm -f signal-engine    # removes only the engine container, not n8n
docker run -d --name signal-engine --network gtm -p 127.0.0.1:8088:8088 -e SSE_TOKEN=pick-a-long-secret --restart unless-stopped signal-engine
```
Then, in both HTTP Request nodes, add the header `Authorization: Bearer pick-a-long-secret`.

## If something fails
| Error | Fix |
|---|---|
| n8n says `ENOTFOUND signal-engine` | Step 3 wasn't done for the right container. Run `docker network inspect gtm` and check n8n is listed |
| `400 'history' is required` | A tab name doesn't match, or the tab is empty |
| `400 bad input` | A date isn't in YYYY-MM-DD format, or `replied` isn't 0/1 |
| Telegram `Forbidden: bot can't send messages to the bot` | The chat ID is the bot's own ID (the number at the start of its token). Use **your** ID from @userinfobot |
| Telegram `Forbidden: bot was blocked` / no message | Send your bot any message first, so it's allowed to message you |
| Telegram `can't parse entities` | Set the Telegram node's Parse Mode to HTML (the included workflows already do) |
