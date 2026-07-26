import os

SANDBOX_URL = os.environ.get("SANDBOX_URL", "http://localhost:8000")

# Which AI provider powers the operator: "gemini" (free tier) or "anthropic" (paid, computer-use tool)
PROVIDER = os.environ.get("OPERATOR_PROVIDER", "gemini")

ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
MODEL = os.environ.get("OPERATOR_MODEL", "claude-sonnet-4-6")

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")

# Safety / reliability limits
MAX_STEPS_PER_TASK = int(os.environ.get("MAX_STEPS_PER_TASK", 40))
MAX_VERIFICATION_RETRIES = int(os.environ.get("MAX_VERIFICATION_RETRIES", 2))
STEP_TIMEOUT_SECONDS = int(os.environ.get("STEP_TIMEOUT_SECONDS", 30))

DISPLAY_WIDTH = 1280
DISPLAY_HEIGHT = 800

LOG_DIR = os.environ.get("LOG_DIR", "./logs")
