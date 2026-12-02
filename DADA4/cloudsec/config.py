"""Settings every other module reads. Given."""
import os

from dotenv import load_dotenv

load_dotenv()

HERE = os.path.dirname(os.path.abspath(__file__))
BUNDLE = os.path.dirname(HERE)
PAST_CASES_FILE = os.path.join(BUNDLE, "past_cases.json")
RESULTS = os.path.join(BUNDLE, "results")

# Your computer and your deployed app can use the same Supabase project. run_local.py sets DADA4_WHERE to
# local, so each one has its own cases and its own memory.
WHERE = "local" if os.getenv("DADA4_WHERE") == "local" else "deployed"
CASES = ("dada4_cases", WHERE)              # the folders that were made public in the app
PAST_CASES = ("dada4_past_cases", WHERE)    # the agent's memory

# The app has no sign-in. This stops someone who finds it from making any number of cases.
MAX_CASES = 50

# The chat model. The Gemini free tier allows 15 requests a minute and 500 a day.
CHAT_MODEL = "gemini-3.5-flash-lite"

# CHAT_BACKEND in .env can be gemini, ollama, openai, anthropic, or nvidia.
CHAT_BACKEND = os.getenv("CHAT_BACKEND", "gemini")
OLLAMA_CHAT_MODEL = os.getenv("OLLAMA_CHAT_MODEL", "qwen3.5:9b")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-haiku-5-5")
NVIDIA_MODEL = os.getenv("NVIDIA_MODEL", "nvidia/nemotron-3.5-bolt-e4b")


def chat():
    """The chat model."""
    if CHAT_BACKEND == "ollama":
        from langchain_ollama import ChatOllama
        return ChatOllama(model=OLLAMA_CHAT_MODEL, reasoning=False)
    if CHAT_BACKEND == "openai":
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model=OPENAI_MODEL)
    if CHAT_BACKEND == "anthropic":
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(model=ANTHROPIC_MODEL)
    if CHAT_BACKEND == "nvidia":
        from langchain_nvidia_ai_endpoints import ChatNVIDIA
        return ChatNVIDIA(model=NVIDIA_MODEL)
    if CHAT_BACKEND != "gemini":
        raise ValueError(f"CHAT_BACKEND is {CHAT_BACKEND!r}. Use gemini, ollama, openai, anthropic, or nvidia.")
    from langchain_google_genai import ChatGoogleGenerativeAI
    return ChatGoogleGenerativeAI(model=CHAT_MODEL, max_retries=8)


def model_name():
    """The model the current settings use, for the results files."""
    return {"ollama": OLLAMA_CHAT_MODEL, "openai": OPENAI_MODEL,
            "anthropic": ANTHROPIC_MODEL, "nvidia": NVIDIA_MODEL}.get(CHAT_BACKEND, CHAT_MODEL)
