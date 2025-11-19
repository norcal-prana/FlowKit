# GitForce Sync

**GitForce Sync** is a powerful command-line utility designed to facilitate one-way synchronization of file changes between **GitLab** repositories and **Perforce (P4) changelists**. It is intended to function as a bridge, similar in concept to tools like Git Fusion or git-p4, ensuring consistency between source control systems used in mixed environments.

The script supports bi-directional sync operations and handles the necessary file staging, reconciliation, and date preservation.

---

## Features

* **Bi-Directional Sync:** Supports syncing **P4 Changelist → GitLab Commit** and **GitLab Commit → P4 Changelist**.
* **Atomic Operations:** Executes synchronization based on a single, verifiable source reference (P4 changelist number or GitLab commit SHA).
* **Environment Setup:** Includes dedicated platform-specific scripts (`.ps1` for Windows, `.sh` for Linux) to quickly set up the required Python environment and dependencies.
* **Date Preservation:** Preserves the original submission date from the source system (P4 changelist date or Git commit date) when creating the corresponding commit/changelist in the destination system.
* **Dry Run Support:** Safely preview all actions without making permanent changes to either repository.
* **Stage-Only Mode:** Perform file copy and reconciliation/staging without submitting/committing, allowing for manual review.

---

## Prerequisites

Before running the synchronization script, the following prerequisites must be met:

1.  **Python 3.8+** (Required for the main script and dependencies)
2.  **Git Command Line Client** (Required for cloning and committing)
3.  **Perforce Command Line Client (`p4`)** (Required for all P4 operations)
4.  **Valid Perforce Login** (`p4 login` must be successfully completed)

The included setup scripts (`setup_gitforce_env.ps1` or `setup_gitforce_env.sh`) will attempt to install these prerequisites for you.

---

## Setup & Installation

### 1. Initialize Project Environment

Use the appropriate setup script for your operating system to create the project directory, install dependencies, and set up the virtual environment.

| Operating System | Command |
| :--- | :--- |
| **Windows** (PowerShell) | `.\setup_gitforce_env.ps1` |
| **Linux/macOS** (Bash) | `./setup_gitforce_env.sh` |

### 2. Configure Credentials

The setup script creates a sample **`.env`** file. You **must** edit this file and provide your actual credentials and project mappings.

```ini
# --- .env Configuration ---
GITLAB_URL=[https://your.gitlab.server.com](https://your.gitlab.server.com)
GITLAB_TOKEN=your_private_gitlab_access_token

P4_SERVER=perforce:1666
P4_USER=your_p4_user
P4_CLIENT=your_p4_client_name  # Optional, but helpful
P4_DEPOT_PATH=//depot/main/project  # Base path for client view

# Mappings: Git Project ID (Key) : P4 Depot Path (Value)
# Required for project validation
PROJECT_MAPPINGS="123456://depot/main/project-1, 789012://depot/main/project-2"
````

### 3\. Activate Environment

You must activate the virtual environment before running the sync script:

| Operating System | Command |
| :--- | :--- |
| **Windows** (PowerShell) | `.\activate_env.ps1` |
| **Linux/macOS** (Bash) | `source activate_env.sh` |

### 4\. Test Connectivity

It is highly recommended to test all connections before attempting a sync:

| Operating System | Command |
| :--- | :--- |
| **Windows** | `.\helpers\test_connectivity.ps1` |
| **Linux/macOS** | `./helpers/test_connectivity.sh` |

-----

## Usage

Run the main script (`gitforce_sync.py`) with the required arguments.

### A. P4 to GitLab Sync

Syncs a submitted Perforce changelist to a GitLab repository.

| Argument | Description | Requirement |
| :--- | :--- | :--- |
| `--sync-direction` | `p4-to-gitlab` | **Required** |
| `--changelist` | The submitted P4 changelist number (e.g., `12345`). | **Required** |
| `--git-project-id` | The target GitLab project ID (e.g., `12345`). | **Required** |
| `--commit` | Flag to commit and push to GitLab. (Omit for stage-only). | *Optional* |
| `--dry-run` | Flag to preview P4 sync and Git commit without execution. | *Optional* |

```ini
# Example 1: DRY RUN (Recommended first)
python gitforce_sync.py --sync-direction p4-to-gitlab --changelist 12345 --git-project-id 12345 --dry-run

# Example 2: FULL COMMIT
python gitforce_sync.py --sync-direction p4-to-gitlab --changelist 12345 --git-project-id 12345 --commit
```

### B. GitLab to P4 Sync

Syncs a specific GitLab commit to a Perforce depot path.

| Argument | Description | Requirement |
| :--- | :--- | :--- |
| `--sync-direction` | `gitlab-to-p4` | **Required** |
| `--commit-id` | The GitLab commit SHA (full or short) (e.g., `abc123def456`). | **Required** |
| `--git-project-id` | The source GitLab project ID (e.g., `12345`). | **Required** |
| `--commit` | Flag to submit the P4 changelist. (Omit for stage/reconcile-only). | *Optional* |

```ini
# Example 1: STAGE ONLY (Reconcile P4 files, but DO NOT submit)
python gitforce_sync.py --sync-direction gitlab-to-p4 --commit-id abc123def456 --git-project-id 12345

# Example 2: FULL SUBMIT
python gitforce_sync.py --sync-direction gitlab-to-p4 --commit-id abc123def456 --git-project-id 12345 --commit
```

-----

## Cleanup

The script automatically cleans up temporary P4 client specs and attempts to disconnect from Perforce. Temporary Git and P4 workspace directories are intentionally **left intact** in the operating system's temp folder after the sync to allow for post-execution inspection or debugging.

```ini
# Use your operating system's methods to clear temporary files if needed.
```

-----

## LLM Usage Note

Most of the code in this repository was created with the assistance of an LLM. While it has been thoroughly reviewed, tested, and works as expected in my environment, there is no guarantee that it will behave appropriately in yours.