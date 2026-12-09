"""Shared constants for the momentum assessment."""

from pathlib import Path

WINDOW_START = 1795392000
WINDOW_END = 1795996800
DATA_DIR = Path("data")
RAW_DIR = DATA_DIR / "raw"
LLM_DIR = DATA_DIR / "llm"
DAY = 86400
EARLY_DAYS = 2
BOT_LOGINS = {
    "dependabot",
    "github-actions",
    "renovate",
    "dependabot-preview",
    "pre-commit-ci",
    "codecov",
    "allcontributors",
    "imgbot",
    "greenkeeper",
    "snyk-bot",
}
INSIDER_ASSOCIATIONS = {"OWNER", "MEMBER", "COLLABORATOR"}
MAX_PAGES = 10
MAX_RATE_LIMIT_WAITS = 3
# Pre-launch commits used to identify the team (most recent 300 is enough to find active devs).
PRE_LAUNCH_COMMIT_PAGES = 3
MIN_HN_POINTS_HIGH_ATTENTION = 50
# High substance needs at least this many distinct strangers engaging (issues/PRs).
MIN_OUTSIDE_PEOPLE_HIGH_SUBSTANCE = 3
# Screen: a 1-point post is only the submitter's own vote (no launch attention to judge).
MIN_HN_POINTS_SCREEN = 2
NEW_REPO_DAYS = 30
README_CHARS = 1500
COMMENT_COUNT = 5
COMMENT_CHARS = 300
ISSUE_TITLE_COUNT = 10
