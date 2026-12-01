# Deploying your app

You'll deploy one app. It has the cloud page, the review page, and your agent, and it saves everything in
your own Supabase project. Before you deploy, finish TODOs 1.1 to 2.3, and check that
`python run_local.py` works.

The app has no sign-in, so share the URL only in your submission.

## Choose a host

You can use any host that:

- **gives your app a public `https://` address, and doesn't ask visitors to log in.** Your app has to
  be at the top of that address, and not under a path such as `/my-app`, because the cloud page is at `/cloud`.
- **runs Python 3.13 as one long-running app.** The agent keeps working after you make a folder public. A
  host that stops your code as soon as it has answered a request won't work. An app that goes to sleep
  when nobody is using it is fine.
- **runs only one copy of your app.** Some hosts start two or more copies. If yours does, set it to one.

Render, Railway, and Fly.io are some examples. Check your host's current plans and prices.

## Settings for any host

| Setting | Value |
|---|---|
| Install | `pip install -r requirements.txt` |
| Start | `python app.py` |
| `GOOGLE_API_KEY` | Your key. To use another provider, see `example.env`. |
| `SUPABASE_DB_URL` | The session pooler string you used in W11a.2 and W11b.1 |
| `PORT` | Many hosts set this for you. If yours doesn't, the app uses port 7861, so set your host's public port to 7861. |

Add the keys in your host's settings, and never in your repository. Ollama on your computer won't work
with your deployed app.

## Example: Render

1. Put your bundle in a GitHub repository of your own, as `DADA4_SPEC.md` explains. `render.yaml` has to
   be at the top of the repository, and not inside a `DADA4` folder. Before you push, run `git status`, and check
   that `.env` is not listed. `.gitignore` should keep it out.
2. In Render, choose **New +** > **Blueprint** and pick the repository. Render reads `render.yaml`.
3. Render asks for two values:
   - `GOOGLE_API_KEY`: your key. If you use OpenAI or Anthropic, enter any text here. After step 4, open
     **Environment**. Set `CHAT_BACKEND` to `openai` or `anthropic`, add `OPENAI_API_KEY` or
     `ANTHROPIC_API_KEY`, and deploy again.
   - `SUPABASE_DB_URL`: your session pooler string.
4. Deploy. The first build takes a few minutes.

A free Render app goes to sleep after 15 minutes without traffic, and takes about a minute to wake up.

## Check your app

1. Open your app's URL. This is the review page. The **Memory** tab should show the four past cases. Your
   deployed app has its own cases and memory, so cases from your computer are not there.
2. Add `/cloud` to the end of the URL. This is the cloud page. Make one of the sample folders public, and
   click **Go to the review page**. The case should be there.
3. While a request is waiting, restart or redeploy your app. Open the review page again, and answer the
   request. Then check the result on the cloud page.

## If something goes wrong

- **`address already in use` when you run `run_local.py`.** Another program is using port 7861, such as a
  Gradio page from a class notebook. Restart that notebook's kernel, or stop the other program. Then run
  `run_local.py` again. On Windows, the message is worded differently.
- **The cloud page says that the app already has 50 cases.** If you need more, change `MAX_CASES` in
  `cloudsec/config.py`.
- **The log says `KeyError: 'SUPABASE_DB_URL'`.** Add `SUPABASE_DB_URL` to your host's settings.
- **The log says `tenant/user ... not found` or `PoolTimeout`.** Your Supabase project may be paused.
  Supabase pauses free projects that have not been used for about a week. Open the project in Supabase,
  restore it if it is paused, and start your app again. If it is not paused, click **Connect**, copy the
  **Session pooler** string again, and check the password. Update `SUPABASE_DB_URL` in `.env` and in
  your host's settings. Check your project again before the deadline.
- **`NotImplementedError`.** A function in `cloudsec/` is still empty. Move your code from the notebook
  into the module, push, and deploy again.
- **"The agent stopped before it finished."** The error is shown next to it. This can happen when you
  reach your model's limit, or when your host restarts the app. When the problem is fixed, click
  **Continue this case**.
