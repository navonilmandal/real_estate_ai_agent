import os
import glob
from dulwich.repo import Repo
from dulwich.ignore import IgnoreFilterManager


IGNORED_PATTERNS = [
    ".env",
    ".venv",
    "__pycache__",
    "*.pyc",
    "*.pyo",
    "*.pyd",
    ".pytest_cache",
    "*.db",
    "*.sqlite3",
    "qdrant_db",
    "logs",
    ".DS_Store",
    ".git"
]


def should_ignore(rel_path: str) -> bool:
    normalized = rel_path.replace("\\", "/")
    parts = normalized.split("/")

    for p in parts:
        if p in [".env", ".venv", "__pycache__", ".pytest_cache", "qdrant_db", "logs", ".git"]:
            return True
        if p.endswith(".db") or p.endswith(".sqlite3") or p.endswith(".pyc"):
            return True
    return False


def stage_and_commit():
    repo = Repo(".")
    ignore_manager = IgnoreFilterManager.from_repo(repo)

    files_to_stage = []
    for root, dirs, files in os.walk("."):
        # Filter directories in-place
        dirs[:] = [d for d in dirs if not should_ignore(os.path.join(root, d))]

        for file in files:
            full_path = os.path.join(root, file)
            rel_path = os.path.relpath(full_path, ".").replace("\\", "/")
            if not should_ignore(rel_path):
                files_to_stage.append(rel_path)

    print(f"Staging {len(files_to_stage)} safe workspace files (excluding .env, *.db, qdrant_db/)...")
    repo.stage(files_to_stage)

    # Check staged files
    print("\nSample staged files:")
    for f in files_to_stage[:15]:
        print(f"  + {f}")
    if len(files_to_stage) > 15:
        print(f"  ... and {len(files_to_stage) - 15} more files.")

    commit_msg = b"Initial commit: Northstar Homes AI Sales Agent prototype with RAG, tool calling, email invites, and evaluation benchmark"
    commit_id = repo.do_commit(
        message=commit_msg,
        committer=b"Navonil Mandal <navonilmandal2003@gmail.com>",
        author=b"Navonil Mandal <navonilmandal2003@gmail.com>",
    )

    print(f"\n[SUCCESS] Committed {len(files_to_stage)} files locally! Commit SHA: {commit_id.decode('utf-8')[:8]}")

    # Set remote URL
    config = repo.get_config()
    config.set((b"remote", b"origin"), b"url", b"https://github.com/navonilmandal/real_estate_ai_agent.git")
    config.write_to_path()
    print("Remote URL set to: https://github.com/navonilmandal/real_estate_ai_agent.git")


if __name__ == "__main__":
    stage_and_commit()
