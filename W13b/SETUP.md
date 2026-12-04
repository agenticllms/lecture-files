# W13b setup: a Discord bot for approvals

In W13a, the support agent stopped at the review node and waited, and we answered it from a notebook cell or the
review page. In W13b, the agent sends its approval request to a supervisor as a Discord message with Approve and
Reject buttons, and the supervisor's click resumes the graph. To do that, you need a Discord server, a bot in that
server, and three values in your `.env` file. It takes about ten minutes.

You need a Discord account. If you don't have one, create it at https://discord.com/register.

## 1. Create a server

In the Discord app, click **+** at the bottom of the server list, choose **Create My Own**, then **For me and my
friends**, and name it, for example `Support Desk`. Then create a text channel for the requests: click **+** next to
**Text Channels** and name it `refund-approvals`.

Use your own server, not the course server. The bot can read everything in the channels it can see.

## 2. Create the bot

1. Go to https://discord.com/developers/applications and click **New Application**. Name it, for example
   `Refund Agent`, and accept the terms.
2. Open the **Installation** tab. Set **Install Link** to **None** and save. (Without this, Discord won't let you make
   the bot private in the next step.)
3. Open the **Bot** tab.
   - Turn off **Public Bot**, so that only you can add it to a server. Save.
   - Leave the three **Privileged Gateway Intents** off. The bot only needs button clicks, not the text of
     messages.
   - Click **Reset Token**, confirm, and copy the token. Discord shows it only once. If you lose it, reset it again.
4. Open the **OAuth2** tab and scroll to **OAuth2 URL Generator**. Under **Scopes**, check **bot**. Under **Bot
   Permissions**, check **View Channels**, **Send Messages**, **Embed Links**, and **Read Message History**.
   Copy the URL at the bottom, open it in your browser, choose your server, and click **Authorize**.

The bot now appears in your server's member list, offline. It comes online when your code runs.

## 3. Copy the ids

Discord hides ids until you turn on Developer Mode: open **User Settings → Advanced** and turn on **Developer Mode**.
Then:

- Right-click the `refund-approvals` channel and choose **Copy Channel ID**.
- Right-click your own name (in the member list, or on one of your messages) and choose **Copy User ID**. You'll be
  the supervisor; only this account's clicks count.

## 4. Add them to `.env`

Add three lines to the `.env` file in your project folder:

```
DISCORD_BOT_TOKEN=the token from step 2
DISCORD_CHANNEL_ID=the channel id from step 3
DISCORD_SUPERVISOR_ID=your user id from step 3
```

The token gives full control of your bot. Keep it in `.env`, which is in your `.gitignore`. Don't paste it in a
notebook cell or commit it. If it ever ends up on GitHub, reset it in the Developer Portal right away; Discord also
resets tokens that it finds in public repositories.

## 5. Install discord.py and check the setup

In your project folder:

```bash
uv pip install discord.py
```

Then run `check_discord.py` from your `W13b` folder:

```bash
uv run python check_discord.py
```

It logs in as your bot, posts a made-up refund request in your channel, and waits. Click **Approve**, or click
**Reject** and type a reason. In the terminal, you should see:

```
1. Logged in as Refund Agent#1234.
2. Found the channel #refund-approvals in Support Desk.
3. Posted the request. Click Approve or Reject in Discord (you have 5 minutes).
4. The supervisor decided: {'approved': True}
   Your setup works. This dictionary is what W13b passes to Command(resume=...).
```

In Discord, the buttons are replaced by the decision, so nobody can decide twice. If you ask a friend to click,
they get a message that only the supervisor can decide.

## If something goes wrong

| What you see | What to do |
|---|---|
| `... is missing from your .env file` | Add the line in step 4, and run the script from your project folder. |
| `Discord rejected the token` | Reset the token on the **Bot** tab and copy the new one into `.env`. |
| `The bot can't see channel ...` | The channel id is wrong, or the bot isn't in your server. The script prints an invite link; open it and choose your server. |
| `The bot can see the channel but can't post in it` | In the channel's settings, under **Permissions**, allow **Send Messages** for the bot. |
| `Private application cannot have a default authorization link` | Do step 2.2: set **Install Link** to **None**, save, then turn off **Public Bot**. |
| `ModuleNotFoundError: No module named 'discord'` | Run `uv pip install discord.py`. The package is named `discord.py`, but you import `discord`. |
| `SSL: CERTIFICATE_VERIFY_FAILED` on a Mac | Run `/Applications/Python\ 3.x/Install\ Certificates.command` for your Python version, as in Week 9b. |
