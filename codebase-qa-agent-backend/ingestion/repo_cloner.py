"""
ingestion/repo_cloner.py
------------------------
Clones a GitHub repo to a local directory.
Uses GitPython under the hood.


Usage:
    from ingestion.repo_cloner import clone_repo
    local_path = clone_repo("https://github.com/user/repo")
"""


import os
import shutil
from git import Repo
from dotenv import load_dotenv


load_dotenv()


CLONE_BASE_DIR = os.getenv("REPO_CLONE_DIR", "./cloned_repos")




def clone_repo(github_url: str, force_reclone: bool = False) -> str:
    """
    Clones a GitHub repo locally.


    Args:
        github_url   : Full GitHub URL e.g. https://github.com/tiangolo/fastapi
        force_reclone: If True, deletes existing clone and re-clones fresh


    Returns:
        Local path where the repo was cloned (str)
    """
    # Derive a folder name from the URL  e.g. "fastapi" from ".../fastapi"
    repo_name = github_url.rstrip("/").split("/")[-1].replace(".git", "")
    local_path = os.path.join(CLONE_BASE_DIR, repo_name)


    os.makedirs(CLONE_BASE_DIR, exist_ok=True)


    if os.path.exists(local_path):
        if force_reclone:
            print(f"[repo_cloner] Removing existing clone at {local_path}")
            shutil.rmtree(local_path)
        else:
            print(f"[repo_cloner] Repo already cloned at {local_path}. Skipping.")
            return local_path


    print(f"[repo_cloner] Cloning {github_url} → {local_path} ...")
    Repo.clone_from(github_url, local_path)
    print(f"[repo_cloner] Done.")
    return local_path




def get_python_files(repo_path: str) -> list[str]:
    """
    Walks the cloned repo and returns all .py file paths.
    Skips common noise folders like __pycache__, .git, venv, node_modules.


    Args:
        repo_path: Local path to the cloned repo


    Returns:
        List of absolute paths to .py files
    """
    SKIP_DIRS = {"__pycache__", ".git", "venv", ".venv", "node_modules", "dist", "build"}


    python_files = []
    for root, dirs, files in os.walk(repo_path):
        # Prune skip directories in-place so os.walk doesn't descend into them
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]


        for file in files:
            if file.endswith(".py"):
                python_files.append(os.path.join(root, file))


    print(f"[repo_cloner] Found {len(python_files)} Python files in {repo_path}")
    return python_files




if __name__ == "__main__":
    # Quick test — clone a small public repo
    path = clone_repo("https://github.com/tiangolo/fastapi")
    files = get_python_files(path)
    print(f"Sample files: {files[:5]}")



