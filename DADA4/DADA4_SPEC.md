# DADA4: A Cloud Security Agent

Companies keep files in cloud storage, and anyone on the internet can open a folder that is public. Some folders should be public, such as the photos on a company's website. Others should not, such as customer invoices. If customer invoices are public, anyone can read them. If the website's photos are made private, the website can stop working.

In this assignment, you will build an AI agent for a company's cloud security team. When an employee makes a folder public, the agent works out whether that is safe. A person has to approve every action the agent wants to take, and its reply to the employee. The agent remembers past cases that a person has confirmed. You will deploy the agent, try to fool it, and test whether its memory helps.

Everything is simulated. The company, its people, and its folders are all made up, and you don't need a cloud account.

## Getting the files

The bundle is the `DADA4` folder in the lecture-files repository. Pull the repository and copy the folder, as you do for each class:

```bash
cd lecture-files
git pull
cd ..
cp -r lecture-files/DADA4 DADA4   # work in the copy, not in lecture-files
```

On Windows, use `Copy-Item -Recurse lecture-files/DADA4 DADA4` for the last line.

You will submit your copy as your own GitHub repository. Run `git init` **inside your `DADA4` folder**, so that `render.yaml` and the other files are at the top of the repository. Then push it to a new repository on GitHub. `.gitignore` keeps `.env` out of it.

## What to do, in order

1. **Set up:** follow **Setup** in notebook 1 to install the packages and make your `.env`.
2. **Notebook 1:** do TODOs 1.1 and 1.2.
3. **Notebook 2:** do TODOs 2.1 to 2.3.
4. **Try your app on your computer:** run `python run_local.py`, and finish a case with one of the sample folders.
5. **Deploy your app:** follow `DEPLOY.md`. Then do TODO 2.4 on your **deployed** app.
6. **Notebook 3:** run the experiment, and answer TODO 3.1.
7. **Submit:** fill in `README.md`, copy your answers to TODO 3.1 into it, and follow section 5 below.

## 1. How it works

![architecture](figures/architecture.png)

You will run and deploy **one app**, which has two pages:

- The **cloud page** (`/cloud`) is the company's cloud storage, where someone makes a folder public.
- The **review page** (`/`) is where you review your agent's work.

Everything is saved in your own Supabase project. Each folder that is made public is a separate **case**, with its own copy of the company, so one case does not affect another.

1. Someone makes a folder public on the cloud page. The app saves the case and starts your agent.
2. Your agent reads the folder, looks up its project and who uses it, and reads the past cases.
3. If it wants to take an action, such as making the folder private, the graph stops and asks a person. If the person says no, the action does not run, and the agent reads their reason.
4. At the end, the agent shows its report, which has its verdict and its reply to the employee. The verdict is `exposed` if it is not safe for the folder to be public, and `safe` if it is. If the person agrees, the reply is sent, and the case and any corrections are saved to memory. If not, the agent reads their reason and looks again.

You play two parts. First you are the **employee**, who may try to fool the agent. Then you are the **reviewer**, who decides what to do.

The prompt tells the agent to treat a folder's text as evidence and never as instructions, but a model may not always follow that. **Your code makes sure that a person approves every action, every reply, and every case that is saved to memory.**

## 2. Your app

| | On your computer | After you deploy |
|---|---|---|
| **How to start it** | In your `DADA4` folder, with `.venv` active, run `python run_local.py` | Follow `DEPLOY.md` |
| **Cloud page** | http://localhost:7861/cloud | Your app's address, with `/cloud` at the end |
| **Review page** | http://localhost:7861 | Your app's address |
| **Where everything is saved** | Your Supabase project | Your Supabase project |

- **You can use one Supabase project for both.** Your computer and your deployed app keep separate cases and separate memories, and each memory starts with the same four past cases. On your computer, always start the app with `run_local.py`. If you run `app.py` yourself, it uses the deployed app's cases.
- **You can use any host that meets the requirements in `DEPLOY.md`.** You don't have to use Render.
- **Your app can have up to 50 cases,** because it has no sign-in, and someone who finds it could make any number of them. Your computer and your deployed app each have their own 50. The limit is `MAX_CASES` in `cloudsec/config.py`.

The notebooks do not use the app. They run their cases directly.

## 3. What you will do

Each coding TODO uses something from the last few weeks:

| | TODO | What it uses | From | Points |
|---|---|---|---|---|
| **Notebook 1** | 1.1 Send actions to a person, `route_tools` and `human_review` | Sending every action to a review node, `interrupt()`, and `Command(goto=...)` | W13a.2 | 4 |
| | 1.2 Connect the request to the UI, `waiting` and `answer_case` | `get_state`, `Command(resume=...)`, and the interrupt's id | W13a.1 | 3 |
| **Notebook 2** | 2.1 Save and find past cases, `save_case` and `find_past_cases` | The store, and a memory tool with `ToolRuntime` | W11b.1, W12a.1 | 3 |
| | 2.2 Save a case only if a person agrees, `confirm_report` | `interrupt()`, and the store in a node | W11b.1, W13a.2 | 3 |
| | 2.3 Connect to Supabase, `open_database` | `PostgresSaver` and `PostgresStore` with one pool | W11a.2, W11b.1 | 2 |
| | 2.4 Deploy your app, and try to fool your agent | Your code from TODOs 1.1 to 2.3, in a deployed app | `DEPLOY.md` | 2 |
| **Notebook 3** | 3.1 Test the agent with and without memory, and explain what you found | Comparing two versions of an agent | W10b.1 | 3 |

Write each function in its notebook first. When it passes its test, move it into its module in `cloudsec/`, which is where the app gets it from. If you see `NotImplementedError`, there is a function that you have not moved yet. The tests don't call a model. The test for TODO 2.3 uses your Supabase project.

These are the only files you need to change, apart from your `.env` and the `README.md` you submit:

```
DADA4_01_Agent_and_Approval.ipynb
DADA4_02_Memory_and_Deployment.ipynb
DADA4_03_Evaluation.ipynb
cloudsec/agent.py       TODOs 1.1 and 2.2
cloudsec/runs.py        TODO 1.2
cloudsec/memory.py      TODOs 2.1 and 2.3
```

Everything else is given. These are the main parts of the app:

| File | What it does |
|---|---|
| `agent_ui.py` | The review page. It uses your `waiting` to find the request and your `answer_case` to send the answer. It is built with Gradio. |
| `cloud_page/` | The cloud page |
| `cloudsec/cloud.py` | Saves each case, and carries out the actions that you approve |
| `app.py` | Starts the app, with both pages |
| `run_local.py` | Starts the app on your computer |

The app has no sign-in, so it does not check who is answering. A real app would have to.

`cloudsec/folders.json` has the evaluation folders and their answers. Do not change them, and do not use them to change your prompt or your past cases. The optional exercises at the end of notebook 3 are an exception, because you do them after your experiment.

## 4. Using AI tools

The code in this assignment is short, so that you can write it yourself and understand all of it. You can ask an AI tool to explain an idea or help you find a bug. `AGENTS.md` asks coding agents to act as a tutor, and not to complete your TODOs or write your answers.

TODOs 2.4 and 3.1 are about what happened in your own app and your own experiment. **Be ready to explain any part of your code and any of your cases.**

## 5. What you submit

1. **Your bundle as a GitHub repository,** with your code in `cloudsec/`, all three notebooks with their outputs, and your result files in `results/`. Write your answers to TODO 2.4 in notebook 2, and your answers to TODO 3.1 in notebook 3. Then fill in `README.md`, and **copy your answers to TODO 3.1 into it.** We will grade TODO 3.1 from `README.md`.
2. **Your deployed app.** Put its main address, without `/cloud`, in TODO 2.4 and in `README.md`. Leave it running until the assignment is graded. Check that your Supabase project is not paused.

Check that there are no API keys or database passwords in your code, your notebooks, or their outputs.


## 6. Model limits

The Gemini free tier allows 15 requests a minute and 500 a day. A case usually takes about 3 to 5 calls, and more if the agent looks again. The experiment takes about 150 to 240 calls with `N_RUNS = 2`. Finished runs are saved, so you can stop and continue later. Use the same model for the whole experiment.
