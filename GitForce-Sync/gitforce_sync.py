#!/usr/bin/env python3
"""
GitForce Sync - Synchronizes changes between GitLab and Perforce repositories
Mimics the behavior of Git Fusion and git-p4

Execution Examples
# Dry run sync from Perforce to GitLab
python gitforce_sync.py --sync-direction p4-to-gitlab --changelist 12345 --git-project-id 12345 --dry-run

# Stage-only sync from GitLab to Perforce
python gitforce_sync.py --sync-direction gitlab-to-p4 --commit-id abc123def456 --git-project-id 12345

# Full sync from Perforce to GitLab with commit
python gitforce_sync.py --sync-direction p4-to-gitlab --changelist 12345 --git-project-id 12345 --commit

# Full sync from GitLab to Perforce with submit
python gitforce_sync.py --sync-direction gitlab-to-p4 --commit-id abc123def456 --git-project-id 12345 --commit
"""

import os
import sys
import platform
import argparse
import logging
import tempfile
import shutil
import random
import string
from pathlib import Path
from typing import Dict, List, Tuple, Optional
import subprocess

try:
    from P4 import P4, P4Exception
except ImportError:
    print("Error: P4Python module not found. Please install it with: pip install p4python")
    sys.exit(1)

try:
    import gitlab
except ImportError:
    print("Error: python-gitlab module not found. Please install it with: pip install python-gitlab")
    sys.exit(1)

try:
    from dotenv import load_dotenv
except ImportError:
    print("Error: python-dotenv module not found. Please install it with: pip install python-dotenv")
    sys.exit(1)

__version__ = "1.0.0"

# Load environment variables
load_dotenv()

class GitForceSync:
    def __init__(self, sync_direction: str, git_project_id: str, dry_run: bool = False, stage_only: bool = True, commit: bool = False):
        self.sync_direction = sync_direction
        self.git_project_id = git_project_id
        self.dry_run = dry_run
        self.stage_only = stage_only
        self.commit = commit

        # Setup logging
        self.setup_logging()

        # Print script name and version to start
        script_name = os.path.basename(sys.argv[0])
        self.logger.info(f"Starting {script_name} v{__version__}")

        # Initialize connections
        self.p4 = None
        self.gl = None
        self.temp_p4_client = None
        self.temp_git_workspace = None

        # Load configuration
        self.load_config()

        # Validate and filter project mappings
        self.validate_and_filter_project_mapping(self.git_project_id)

        # Initialize connections
        self.init_perforce()
        self.init_gitlab()

    def setup_logging(self):
        """
        Setup logging to both console and file

        Args:
            None

        Returns:
            None
        """
        self.logger = logging.getLogger('gitforce_sync')
        self.logger.setLevel(logging.INFO)

        # Create formatter
        formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s', datefmt='%Y-%m-%d %H:%M:%S')

        # Console handler
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        console_handler.setFormatter(formatter)
        self.logger.addHandler(console_handler)

        # File handler
        file_handler = logging.FileHandler('gitforce_sync.log')
        file_handler.setLevel(logging.INFO)
        file_handler.setFormatter(formatter)
        self.logger.addHandler(file_handler)

    def load_config(self):
        """
        Load configuration from environment variables

        Args:
            None

        Raises:
            SystemExit: If a required environment variable is not found.

        Returns:
            None
        """
        required_vars = ['P4_SERVER', 'P4_USER', 'GITLAB_URL', 'GITLAB_TOKEN', 'PROJECT_MAPPINGS']

        for var in required_vars:
            if not os.getenv(var):
                self.logger.error(f"Required environment variable {var} not found")
                sys.exit(1)

        self.p4_server = os.getenv('P4_SERVER')
        self.p4_user = os.getenv('P4_USER')
        self.gitlab_url = os.getenv('GITLAB_URL')
        self.gitlab_token = os.getenv('GITLAB_TOKEN')

        # Parse project mappings
        self.project_mappings = {}
        mappings_str = os.getenv('PROJECT_MAPPINGS', '')
        for mapping in mappings_str.split(','):
            if ':' in mapping.strip():
                project_id, depot_path = mapping.strip().split(':', 1)
                self.project_mappings[project_id.strip()] = depot_path.strip()

        self.logger.info(f"Loaded {len(self.project_mappings)} project mapping(s)")

    def validate_and_filter_project_mapping(self, git_project_id: str) -> None:
        """
        Verify that git_project_id exists in self.project_mappings and filter
        the dictionary to contain only the matching entry.

        Args:
            git_project_id: The project ID from command line argument

        Raises:
            ValueError: If project ID is not found in mappings
        """
        # Verify the git_project_id exists in the mappings
        if git_project_id not in self.project_mappings:
            available_projects = sorted(self.project_mappings.keys())
            self.logger.error(f"Project ID '{git_project_id}' not found. Available: {available_projects}")
            raise ValueError(
                f"Project ID '{git_project_id}' not found in PROJECT_MAPPINGS.\n"
                f"Available projects: {available_projects}"
            )

        # Filter self.project_mappings to contain only the specified project
        self.project_mappings = {git_project_id: self.project_mappings[git_project_id]}

        self.logger.info(f"Using project mapping for: {git_project_id}")
        self.logger.debug(f"Project mapping: {self.project_mappings[git_project_id]}")

    def init_perforce(self):
        """
        Initialize Perforce connection

        Args:
            None

        Raises:
            SystemExit: If connection fails or user is not logged in.

        Returns:
            None
        """
        self.p4 = P4()
        self.p4.port = self.p4_server
        self.p4.user = self.p4_user

        try:
            self.p4.connect()
            # Check if user is logged in
            login_status = self.p4.run('login', '-s')
            self.logger.info("Perforce connection established and user is logged in")
        except P4Exception as e:
            self.logger.error(f"Failed to connect to Perforce, please run 'p4 login' and try again")
            sys.exit(1)

    def init_gitlab(self):
        """
        Initialize GitLab connection

        Args:
            None

        Raises:
            SystemExit: If connection or authentication fails.

        Returns:
            None
        """
        try:
            self.gl = gitlab.Gitlab(self.gitlab_url, private_token=self.gitlab_token)
            self.gl.auth()
            self.logger.info("GitLab connection established")
        except Exception as e:
            self.logger.error(f"Failed to connect to GitLab: {e}")
            sys.exit(1)

    def get_p4_workspace_path(self, depot_path: str) -> str:
        """
        Get workspace path from depot path

        Args:
            depot_path: The Perforce depot path (e.g., //depot/project/...).

        Returns:
            str: The local workspace path if found, otherwise an empty string.
        """
        try:
            where_result = self.p4.run("where", depot_path)
            if where_result:
                workspace_path = where_result[0].get("path", "")
                self.logger.info(f"Workspace path for {depot_path}: {workspace_path}")
                return workspace_path
            else:
                self.logger.error(f"Could not find workspace path for {depot_path}")
                return ""
        except P4Exception as e:
            self.logger.error(f"Error getting workspace path: {e}")
            return ""

    def validate_source_reference(self, changelist: Optional[str] = None, commit_id: Optional[str] = None) -> bool:
        """
        Validate that the specified changelist or commit ID exists in the source system

        Args:
            changelist: Perforce changelist number (for p4-to-gitlab sync)
            commit_id: GitLab commit ID (for gitlab-to-p4 sync)

        Returns:
            bool: True if reference exists and is valid, False otherwise
        """
        if self.sync_direction == 'p4-to-gitlab':
            return self._validate_p4_changelist(changelist)
        elif self.sync_direction == 'gitlab-to-p4':
            return self._validate_gitlab_commit(commit_id)
        else:
            self.logger.error(f"Invalid sync direction: {self.sync_direction}")
            return False

    def _validate_p4_changelist(self, changelist: str) -> bool:
        """
        Validate that a Perforce changelist exists and is submitted

        Args:
            changelist: Perforce changelist number

        Returns:
            bool: True if changelist exists and is submitted, False otherwise
        """
        if not changelist:
            self.logger.error("Changelist number is required for p4-to-gitlab sync")
            return False

        try:
            # Check if changelist exists and get its details
            change_info = self.p4.run('describe', changelist)

            if not change_info:
                self.logger.error(f"Changelist {changelist} not found in Perforce")
                return False

            change_data = change_info[0]

            # Check if changelist is submitted (not pending)
            status = change_data.get('status', '').lower()
            if status == 'pending':
                self.logger.error(f"Changelist {changelist} is still pending (not submitted)")
                return False
            elif status != 'submitted':
                self.logger.error(f"Changelist {changelist} has invalid status: {status}")
                return False

            # Validate that changelist affects files in our mapped depot paths
            affected_files = change_data.get('depotFile', [])
            if not affected_files:
                self.logger.warning(f"Changelist {changelist} contains no files")
                return True  # Still valid, just empty

            # Check if any affected files are in our mapped depot paths
            mapped_paths = list(self.project_mappings.values())
            files_in_scope = []

            for file_path in affected_files:
                for depot_path in mapped_paths:
                    if file_path.startswith(depot_path):
                        files_in_scope.append(file_path)
                        break

            if not files_in_scope:
                self.logger.warning(f"Changelist {changelist} contains no files in mapped depot paths: {mapped_paths}")
                self.logger.warning(f"Affected files: {affected_files[:5]}{'...' if len(affected_files) > 5 else ''}")
                return False

            self.logger.info(f"Validated P4 changelist {changelist}: {len(files_in_scope)} files in scope")
            self.logger.info(f"Changelist description: {change_data.get('desc', 'No description')[:100]}...")

            return True

        except P4Exception as e:
            if 'no such changelist' in str(e).lower():
                self.logger.error(f"Changelist {changelist} does not exist in Perforce")
            else:
                self.logger.error(f"Error validating P4 changelist {changelist}: {e}")
            return False
        except Exception as e:
            self.logger.error(f"Unexpected error validating P4 changelist {changelist}: {e}")
            return False

    def _validate_gitlab_commit(self, commit_id: str) -> bool:
        """
        Validate that a GitLab commit exists in the mapped projects

        Args:
            commit_id: GitLab commit ID (SHA)

        Returns:
            bool: True if commit exists in at least one mapped project, False otherwise
        """
        if not commit_id:
            self.logger.error("Commit ID is required for gitlab-to-p4 sync")
            return False

        # Validate commit ID format (should be SHA-1 hash)
        if len(commit_id) < 7 or len(commit_id) > 40:
            self.logger.error(f"Invalid commit ID format: {commit_id} (should be 7-40 character SHA)")
            return False

        valid_projects = []

        # Check each mapped GitLab project
        for project_id, depot_path in self.project_mappings.items():
            try:
                project = self.gl.projects.get(project_id)

                # Try to get the commit
                commit = project.commits.get(commit_id)

                if commit:
                    valid_projects.append({
                        'project_id': project_id,
                        'project_name': project.name,
                        'depot_path': depot_path,
                        'commit_title': commit.title[:100],
                        'author': commit.author_name,
                        'created_at': commit.created_at
                    })

            except gitlab.exceptions.GitlabGetError as e:
                if e.response_code == 404:
                    self.logger.debug(f"Commit {commit_id} not found in project {project_id}")
                    continue
                else:
                    self.logger.error(f"Error accessing project {project_id}: {e}")
                    continue
            except Exception as e:
                self.logger.error(f"Unexpected error validating commit in project {project_id}: {e}")
                continue

        if not valid_projects:
            self.logger.error(
                f"Commit {commit_id} not found in any mapped GitLab projects: {list(self.project_mappings.keys())}")
            return False

        if len(valid_projects) > 1:
            self.logger.warning(f"Commit {commit_id} found in multiple projects - will sync all:")
            for proj in valid_projects:
                self.logger.warning(
                    f"  - Project {proj['project_id']} ({proj['project_name']}) -> {proj['depot_path']}")

        # Log commit details
        for proj in valid_projects:
            self.logger.info(
                f"Validated GitLab commit {commit_id} in project {proj['project_id']} ({proj['project_name']})")
            self.logger.info(f"  Title: {proj['commit_title']}")
            self.logger.info(f"  Author: {proj['author']}")
            self.logger.info(f"  Created: {proj['created_at']}")
            self.logger.info(f"  Maps to: {proj['depot_path']}")

        return True

    def create_temp_p4_client(self, depot_path: str, tmp_dir_sfx: str) -> str:
        """
        Create temporary Perforce client

        Args:
            depot_path: The Perforce depot path to map in the client view.
            tmp_dir_sfx: A unique suffix for the temporary directory name.

        Raises:
            P4Exception: If there is an error creating or saving the Perforce client spec.

        Returns:
            str: The local root directory path of the created temporary Perforce workspace.
        """
        #temp_root = tempfile.mkdtemp(prefix="gitforce_p4_")
        temp_dir_root = tempfile.gettempdir()
        temp_dir_name = f"gitforce_p4_{tmp_dir_sfx}"
        temp_root = os.path.join(temp_dir_root, temp_dir_name)
        os.makedirs(temp_root, exist_ok=True)

        try:
            temp_client_name = f"gitforce_temp_{os.getpid()}"

            # Create client spec
            client_spec = {
                'Client': temp_client_name,
                'Owner': self.p4.user,
                'Root': temp_root,
                'View': [f"{depot_path}/... //{temp_client_name}/..."],
                'Options': 'allwrite rmdir',
                'LineEnd': 'share'
            }

            #if not self.dry_run:
            self.p4.save_client(client_spec)
            self.p4.client = temp_client_name
            self.logger.info(f"Created temporary P4 workspace: {temp_root}")
            #else:
            #    self.logger.info(f"[DRY RUN] Would create P4 client: {temp_client_name} at {temp_root}")

            self.temp_p4_client = temp_client_name
            return temp_root
        except P4Exception as e:
            self.logger.error(f"Error creating temporary P4 client: {e}")
            raise

    def create_temp_git_workspace(self, project_id: str, tmp_dir_sfx: str) -> str:
        """
        Create temporary Git workspace

        Args:
            project_id: The GitLab project ID to clone.
            tmp_dir_sfx: A unique suffix for the temporary directory name.

        Raises:
            Exception: If there is an error cloning the repository or setting Git configuration.

        Returns:
            str: The local root directory path of the created temporary Git workspace.
        """
        #temp_root = tempfile.mkdtemp(prefix="gitforce_git_")
        temp_dir_root = tempfile.gettempdir()
        temp_dir_name = f"gitforce_git_{tmp_dir_sfx}"
        temp_root = os.path.join(temp_dir_root, temp_dir_name)
        os.makedirs(temp_root, exist_ok=True)

        try:
            project = self.gl.projects.get(project_id)
            clone_url = project.http_url_to_repo.replace('https://', f'https://oauth2:{self.gitlab_token}@')

            if not self.dry_run:
                cmd = ['git', '-c', 'advice.detachedHead=false', 'clone', clone_url, temp_root]
                subprocess.run(cmd, check=True, capture_output=True)

                # Configure line endings for this repository only
                if platform.system() == "Windows":
                    try:
                        subprocess.run(['git', 'config', '--local', 'core.autocrlf', 'input'],
                                       cwd=temp_root, check=True)
                        self.logger.info("Windows platform detected: Local git config 'core.autocrlf' set successfully")
                    except subprocess.CalledProcessError as e:
                        self.logger.error(f"Error setting local git config 'core.autocrlf': {e}")
                else:
                    print(f"Skipping local git config 'core.autocrlf' - not running on Windows (detected: {platform.system()})")

                self.logger.info(f"Created temporary Git workspace: {temp_root}")
            else:
                self.logger.info(f"[DRY RUN] Would clone Git repo to: {temp_root}")

            self.temp_git_workspace = temp_root
            return temp_root
        except Exception as e:
            self.logger.error(f"Error creating temporary Git workspace: {e}")
            raise

    def sync_p4_to_gitlab(self, changelist: Optional[str] = None):
        """
        Sync changes from Perforce to GitLab

        Args:
            changelist: The Perforce changelist number to sync (optional).

        Raises:
            P4Exception: For Perforce errors during sync or reconcile.
            Exception: For Git errors during clone, stage, or commit.

        Returns:
            None
        """
        self.logger.info(f"Starting P4 to GitLab sync (changelist: {changelist})")

        for project_id, depot_path in self.project_mappings.items():
            self.logger.info(f"Processing mapping: {project_id} -> {depot_path}")

            # Create temporary workspaces
            tmp_dir_sfx = ''.join(random.choices(string.ascii_letters + string.digits, k=8))
            p4_workspace = self.create_temp_p4_client(depot_path, tmp_dir_sfx)
            git_workspace = self.create_temp_git_workspace(project_id, tmp_dir_sfx)

            try:
                # Sync Perforce files
                sync_path = f"{depot_path}/..."
                if changelist:
                    sync_path += f"@{changelist}"

                if not self.dry_run:
                    self.p4.run('sync', '-f', sync_path)
                    self.logger.info(f"Synced P4 files from {sync_path}")
                else:
                    self.logger.info(f"[DRY RUN] Would sync P4 files: p4 sync -f {sync_path}")

                # Get changelist details
                change_info = self.get_changelist_info(changelist) if changelist else None

                # Copy files from P4 to Git workspace
                self.copy_files_p4_to_git(p4_workspace, git_workspace)

                # Stage changes in Git
                self.stage_git_changes(git_workspace)

                # Commit if not in stage-only mode
                if not self.stage_only and self.commit:
                    commit_message = self.create_commit_message_from_p4(change_info, depot_path, changelist)
                    self.logger.info(f"Commit message:\n\t{commit_message}")
                    self.commit_git_changes_with_date(git_workspace, commit_message, change_info, project_id)

            finally:
                self.logger.info(f"Completed sync_p4_to_gitlab")
                # Note: Not deleting temp workspaces as per requirements

    def sync_gitlab_to_p4(self, commit_id: Optional[str] = None):
        """
        Sync changes from GitLab to Perforce

        Args:
            commit_id: The GitLab commit ID to sync (optional).

        Raises:
            P4Exception: For Perforce errors during sync, reconcile, or submit.
            Exception: For Git errors during clone or checkout.

        Returns:
            None
        """
        self.logger.info(f"Starting GitLab to P4 sync (commit: {commit_id})")

        for project_id, depot_path in self.project_mappings.items():
            self.logger.info(f"Processing mapping: {project_id} -> {depot_path}")

            # Create temporary workspaces
            tmp_dir_sfx = ''.join(random.choices(string.ascii_letters + string.digits, k=8))
            git_workspace = self.create_temp_git_workspace(project_id, tmp_dir_sfx)
            p4_workspace = self.create_temp_p4_client(depot_path, tmp_dir_sfx)

            try:
                # Checkout specific commit if provided
                if commit_id and not self.dry_run:
                    cmd = ['git', '-c', 'advice.detachedHead=false', 'checkout', commit_id]
                    subprocess.run(cmd, cwd=git_workspace, check=True)
                    self.logger.info(f"Checked out commit {commit_id}")
                elif commit_id:
                    self.logger.info(f"[DRY RUN] Would checkout commit: {commit_id}")

                # Sync P4 workspace
                if not self.dry_run:
                    self.p4.run('sync', '-f', f"{depot_path}/...")
                    self.logger.info(f"Synced P4 workspace")
                else:
                    self.logger.info(f"[DRY RUN] Would sync P4: p4 sync -f {depot_path}/...")

                # Get commit details
                commit_info = self.get_commit_info(project_id, commit_id) if commit_id else None

                # Copy files from Git to P4 workspace
                self.copy_files_git_to_p4(git_workspace, p4_workspace)

                # Reconcile P4 changes
                if self.reconcile_p4_changes(p4_workspace):
                    # Submit if not in stage-only mode
                    if not self.stage_only and self.commit:
                        change_description = self.create_change_description_from_git(commit_info, project_id, commit_id)
                        self.logger.info(f"Change description:\n\t{change_description}")
                        self.submit_p4_changes_with_date(change_description, commit_info)

            finally:
                self.logger.info(f"Completed sync_gitlab_to_p4")
                # Note: Not deleting temp workspaces as per requirements

    def get_changelist_info(self, changelist: str) -> Dict:
        """
        Get Perforce changelist information

        Args:
            changelist: Perforce changelist number.

        Raises:
            P4Exception: If the changelist cannot be retrieved.

        Returns:
            Dict: Dictionary containing changelist details, or an empty dictionary on error.
        """
        try:
            change_info = self.p4.run('describe', changelist)[0]
            return change_info
        except P4Exception as e:
            self.logger.error(f"Error getting changelist info: {e}")
            return {}

    def get_commit_info(self, project_id: str, commit_id: str) -> Dict:
        """
        Get GitLab commit information

        Args:
            project_id: The GitLab project ID.
            commit_id: The GitLab commit ID (SHA).

        Returns:
            Dict: Dictionary containing commit details, or an empty dictionary on error.
        """
        try:
            project = self.gl.projects.get(project_id)
            commit = project.commits.get(commit_id)
            return {
                'id': commit.id,
                'message': commit.message,
                'author_name': commit.author_name,
                'author_email': commit.author_email,
                'created_at': commit.created_at
            }
        except Exception as e:
            self.logger.error(f"Error getting commit info: {e}")
            return {}

    def copy_files_p4_to_git(self, p4_workspace: str, git_workspace: str):
        """
        Copy files from P4 workspace to Git workspace

        Args:
            p4_workspace: Local path to the temporary Perforce client root.
            git_workspace: Local path to the temporary Git repository root.

        Returns:
            None
        """
        if not self.dry_run:
            # Remove existing files in git workspace (except .git)
            for item in Path(git_workspace).iterdir():
                if item.name != '.git':
                    if item.is_dir():
                        shutil.rmtree(item)
                    else:
                        item.unlink()

            # Copy files from P4 workspace
            p4_client_root = Path(p4_workspace) # / self.temp_p4_client
            if p4_client_root.exists():
                for item in p4_client_root.rglob('*'):
                    if item.is_file():
                        rel_path = item.relative_to(p4_client_root)
                        dest_path = Path(git_workspace) / rel_path
                        dest_path.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(item, dest_path)
                        # self.logger.info(f"Copying {item} to {dest_path}...")

            self.logger.info("Copied files from P4 to Git workspace")
        else:
            self.logger.info("[DRY RUN] Would copy files from P4 to Git workspace")

    def copy_files_git_to_p4(self, git_workspace: str, p4_workspace: str):
        """
        Copy files from Git workspace to P4 workspace

        Args:
            git_workspace: Local path to the temporary Git repository root.
            p4_workspace: Local path to the temporary Perforce client root.

        Returns:
            None
        """
        if not self.dry_run:
            # Remove existing files in p4 workspace (except .p4 files/dirs)
            for item in Path(p4_workspace).iterdir():
                if not item.name.startswith('.p4'):
                    if item.is_dir():
                        shutil.rmtree(item)
                    else:
                        item.unlink()
            self.logger.info("Cleaned up existing files in P4 workspace")

            p4_client_root = Path(p4_workspace) # / self.temp_p4_client
            p4_client_root.mkdir(parents=True, exist_ok=True)

            # Copy files from Git workspace (except .git)
            for item in Path(git_workspace).rglob('*'):
                if '.git' not in item.parts and item.is_file():
                    rel_path = item.relative_to(git_workspace)
                    dest_path = p4_client_root / rel_path
                    dest_path.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(item, dest_path)

            self.logger.info("Copied files from Git to P4 workspace")
        else:
            self.logger.info("[DRY RUN] Would copy files from Git to P4 workspace")

    def stage_git_changes(self, git_workspace: str):
        """
        Stage changes in Git

        Args:
            git_workspace: Local path to the temporary Git repository root.

        Raises:
            subprocess.CalledProcessError: If Git commands fail.

        Returns:
            None
        """
        try:
            # First, check what changes exist
            status_result = subprocess.run(
                ['git', 'status', '--porcelain'],
                cwd=git_workspace,
                capture_output=True,
                text=True,
                check=True
            )
            changes = status_result.stdout.strip()

            if changes:
                # Parse and display the changes
                change_lines = changes.split('\n')

                if not self.dry_run:
                    # Add all changes
                    subprocess.run(['git', 'add', '-A'], cwd=git_workspace, check=True)
                    self.logger.info("Staged all Git changes")

                    # Show what was actually staged
                    diff_result = subprocess.run(
                        ['git', 'diff', '--cached', '--name-status'],
                        cwd=git_workspace,
                        capture_output=True,
                        text=True,
                        check=True
                    )

                    if diff_result.stdout.strip():
                        staged_changes = diff_result.stdout.strip().split('\n')
                        self.logger.info(f"Successfully staged {len(staged_changes)} changes:")
                        for change in staged_changes:
                            if change.strip():
                                parts = change.split('\t')
                                if len(parts) >= 2:
                                    change_type = parts[0]
                                    filename = parts[1]
                                    change_desc = self.interpret_git_diff_status(change_type)
                                    self.logger.info(f"  {change_desc}: {filename}")
                    else:
                        self.logger.info("No differences between staged and commited file(s) - repositories are in sync")
                        self.commit = False
                else:
                    self.logger.info("[DRY RUN] Would stage Git changes: git add -A")
                    self.logger.info("[DRY RUN] Changes that would be staged:")
                    for line in change_lines:
                        if line.strip():
                            status_code = line[:2]
                            filename = line[3:]
                            status_description = self.interpret_git_status(status_code)
                            self.logger.info(f"  [DRY RUN] {status_description}: {filename}")
            else:
                self.logger.info("No changes to stage")
                self.commit = False

        except subprocess.CalledProcessError as e:
            self.logger.error(f"Error checking Git status: {e}")
            if not self.dry_run:
                # Fallback to original behavior
                subprocess.run(['git', 'add', '-A'], cwd=git_workspace, check=True)
                self.logger.info("Staged Git changes (fallback)")

    def interpret_git_status(self, status_code: str) -> str:
        """
        Interpret Git status codes

        Args:
            status_code: Two-character code from `git status --porcelain`.

        Returns:
            str: A descriptive interpretation of the status code.
        """
        status_map = {
            ' M': 'Modified (not staged)',
            'M ': 'Modified (staged)',
            'MM': 'Modified (staged and unstaged)',
            'A ': 'Added (staged)',
            'AM': 'Added (staged), then modified',
            'D ': 'Deleted (staged)',
            ' D': 'Deleted (not staged)',
            'R ': 'Renamed (staged)',
            'C ': 'Copied (staged)',
            '??': 'Untracked',
            '!!': 'Ignored',
            'UU': 'Unmerged (both modified)',
            'AA': 'Unmerged (both added)',
            'DD': 'Unmerged (both deleted)'
        }
        return status_map.get(status_code, f'Unknown status ({status_code})')

    def interpret_git_diff_status(self, status_code: str) -> str:
        """
        Interpret Git diff --name-status codes

        Args:
            status_code: One or more character code from `git diff --name-status`.

        Returns:
            str: A descriptive interpretation of the status code.
        """
        status_map = {
            'A': 'Added',
            'M': 'Modified',
            'D': 'Deleted',
            'R': 'Renamed',
            'C': 'Copied',
            'T': 'Type changed',
            'U': 'Unmerged',
            'X': 'Unknown'
        }

        # Handle rename/copy with similarity score (e.g., R100, C075)
        if status_code.startswith('R'):
            return f"Renamed (similarity: {status_code[1:]}%)"
        elif status_code.startswith('C'):
            return f"Copied (similarity: {status_code[1:]}%)"

        return status_map.get(status_code, f'Unknown ({status_code})')

    def reconcile_p4_changes(self, p4_workspace: str):
        """
        Reconcile changes in Perforce (open files for edit/add/delete)

        Args:
            p4_workspace: Local path to the temporary Perforce client root.

        Raises:
            P4Exception: If P4 commands fail during reconcile.

        Returns:
            bool: True if reconcile succeeded (or was a dry run), False on critical failure.
        """
        try:
            p4_client_root = Path(p4_workspace)

            # First, check what changes exist by running reconcile in preview mode
            preview_results = self.p4.run('reconcile', '-n', '-t', f"{p4_client_root}/...")

            if preview_results:
                # Parse and display the changes
                if not self.dry_run:
                    # Actually perform the reconcile
                    self.p4.run('reconcile', '-t', f"{p4_client_root}/...")
                    self.logger.info("Reconciled P4 changes")

                    # Show what was actually reconciled
                    opened_files = self.p4.run('opened')
                    if opened_files:
                        self.logger.info(f"Successfully reconciled {len(opened_files)} changes:")
                        for file_info in opened_files:
                            depot_file = file_info.get('depotFile', '')
                            action = file_info.get('action', '')
                            change_desc = self.interpret_p4_action(action)
                            # Convert depot path to local path for display
                            local_file = file_info.get('clientFile', depot_file)
                            self.logger.info(f"  {change_desc}: {local_file}")
                else:
                    self.logger.info(f"[DRY RUN] Would reconcile P4 changes: p4 reconcile {p4_client_root}/...")
                    self.logger.info("[DRY RUN] Changes that would be reconciled:")
                    for result in preview_results:
                        action = result.get('action', '')
                        depot_file = result.get('depotFile', '')
                        client_file = result.get('clientFile', depot_file)
                        action_description = self.interpret_p4_action(action)
                        self.logger.info(f"  [DRY RUN] {action_description}: {client_file}")
            else:
                self.logger.info("No changes to reconcile")

        except P4Exception as e:
            self.logger.error(f"Error checking P4 reconcile status: {e}")
            if not self.dry_run:
                # Fallback to original behavior
                try:
                    self.p4.run('reconcile', '-t', f"{p4_client_root}/...")
                    self.logger.info("Reconciled P4 changes (fallback)")
                except P4Exception as fallback_e:
                    self.logger.error(f"Error reconciling P4 changes: {fallback_e}")
                    return False
            return False
        return True

    def interpret_p4_action(self, action: str) -> str:
        """
        Interpret Perforce action codes

        Args:
            action: The action string returned by P4 (e.g., 'add', 'edit').

        Returns:
            str: A descriptive interpretation of the action code.
        """
        action_map = {
            'add': 'Added',
            'edit': 'Modified',
            'delete': 'Deleted',
            'move/add': 'Moved/Added',
            'move/delete': 'Moved/Deleted',
            'branch': 'Branched',
            'integrate': 'Integrated',
            'import': 'Imported',
            'purge': 'Purged',
            'archive': 'Archived'
        }
        return action_map.get(action.lower(), f'Unknown action ({action})')

    def create_commit_message_from_p4(self, change_info: Dict, depot_path: str, changelist: str) -> str:
        """
        Create Git commit message from P4 changelist info

        Args:
            change_info: Dictionary containing P4 changelist details.
            depot_path: The P4 depot path used for the sync.
            changelist: The P4 changelist number.

        Returns:
            str: Formatted Git commit message.
        """
        if change_info:
            message = change_info.get('desc', 'No description')
            message += f"\n\n[gitforce-sync: depot-paths = \"{depot_path}/\": change = {changelist}]"
        else:
            message = f"Sync from Perforce changelist {changelist}\n\n[gitforce-sync: depot-paths = \"{depot_path}/\": change = {changelist}]"
        return message

    def create_change_description_from_git(self, commit_info: Dict, project_id: str, commit_id: str) -> str:
        """
        Create P4 change description from Git commit info

        Args:
            commit_info: Dictionary containing GitLab commit details.
            project_id: The GitLab project ID used for the sync.
            commit_id: The GitLab commit ID (SHA).

        Returns:
            str: Formatted P4 change description.
        """
        if commit_info:
            description = commit_info.get('message', 'No message')
            description += f"\n\n[gitforce-sync: project-id = \"{project_id}\": commit = {commit_id}]"
        else:
            description = f"Sync from GitLab commit {commit_id}\n\n[gitforce-sync: project-id = \"{project_id}\": commit = {commit_id}]"
        return description

    def commit_git_changes_with_date(self, git_workspace: str, message: str, change_info: Dict, project_id: str):
        """
        Commit changes to Git with preserved P4 changelist date and push

        Args:
            git_workspace: Local path to the temporary Git repository root.
            message: The commit message string.
            change_info: Dictionary containing P4 changelist details (used for date).
            project_id: The GitLab project ID.

        Raises:
            subprocess.CalledProcessError: If Git commands fail during branch, commit, or push.

        Returns:
            None
        """
        if self.prompt_user_confirmation("GitLab commit"):
            if not self.dry_run:
                try:
                    # Get current branch name dynamically
                    result = subprocess.run(
                        ['git', 'branch', '--show-current'],
                        cwd=git_workspace,
                        capture_output=True,
                        text=True,
                        check=True
                    )
                    current_branch = result.stdout.strip()

                    if not current_branch:
                        # Fallback for older Git versions or detached HEAD
                        result = subprocess.run(
                            ['git', 'rev-parse', '--abbrev-ref', 'HEAD'],
                            cwd=git_workspace,
                            capture_output=True,
                            text=True,
                            check=True
                        )
                        current_branch = result.stdout.strip()

                        # If still in detached HEAD, use default branch
                        if current_branch == 'HEAD':
                            current_branch = self.get_default_branch(project_id)
                            subprocess.run(['git', 'checkout', '-b', current_branch],
                                           cwd=git_workspace, check=True)

                    self.logger.info(f"Current branch: {current_branch}")

                    # Prepare commit command with date preservation
                    commit_cmd = ['git', 'commit', '-m', message]
                    env = os.environ.copy()

                    if change_info and 'time' in change_info:
                        # Convert P4 timestamp to Git format
                        import datetime
                        p4_timestamp = int(change_info['time'])

                        # Use both environment variables and --date flag for maximum compatibility
                        git_date_iso = datetime.datetime.fromtimestamp(p4_timestamp).isoformat()
                        git_date_readable = datetime.datetime.fromtimestamp(p4_timestamp).strftime('%Y-%m-%d %H:%M:%S')

                        # Also use --date flag as alternative approach
                        commit_cmd.extend(['--date', git_date_readable])

                        self.logger.info(f"Preserving original commit date: {git_date_readable}")

                    try:
                        # Commit with preserved date
                        subprocess.run(commit_cmd, cwd=git_workspace, env=env, check=True)

                        # Push to the current branch
                        subprocess.run(['git', 'push', 'origin', current_branch],
                                       cwd=git_workspace, check=True)

                        self.logger.info(f"Committed and pushed changes to GitLab branch: {current_branch}")
                    except subprocess.CalledProcessError as e:
                        self.logger.error(f"Error running git commit and push: {e}")

                except subprocess.CalledProcessError as e:
                    self.logger.error(f"Error running git commit and push: {e}")
                    raise
            else:
                date_info = ""
                if change_info and 'time' in change_info:
                    import datetime
                    p4_timestamp = int(change_info['time'])
                    git_date = datetime.datetime.fromtimestamp(p4_timestamp).strftime('%Y-%m-%d %H:%M:%S')
                    date_info = f" with preserved date: {git_date}"
                self.logger.info(f"[DRY RUN] Would commit to Git: {message}{date_info}")
        else:
            self.logger.info("GitLab commit cancelled by user")

    def get_default_branch(self, project_id: str) -> str:
        """
        Get the default branch for a GitLab project

        Args:
            project_id: The GitLab project ID.

        Returns:
            str: The name of the default branch, or "main" as a fallback.
        """
        try:
            project = self.gl.projects.get(project_id)
            return project.default_branch
        except Exception as e:
            self.logger.warning(f"Could not get default branch from GitLab: {e}")
            return "main"  # fallback

    def parse_submit_result(self, submit_result: List, fallback_change_num: str) -> str:
        """
        Parse submit result to extract the submitted changelist number

        Args:
            submit_result: The list returned by `p4 submit`.
            fallback_change_num: The known temporary changelist number to use if parsing fails.

        Returns:
            str: The final submitted changelist number.
        """
        if not submit_result:
            return fallback_change_num

        result = submit_result[0]

        # Handle dictionary result
        if isinstance(result, dict):
            # Try common keys
            for key in ['submittedChange', 'change', 'changeNumber']:
                if key in result:
                    return str(result[key])

        # Handle string result
        elif isinstance(result, str):
            import re
            # Look for patterns like "Change 12345 submitted"
            patterns = [
                r'Change (\d+) submitted',
                r'submitted.*?(\d+)',
                r'changelist (\d+)',
            ]

            for pattern in patterns:
                match = re.search(pattern, result, re.IGNORECASE)
                if match:
                    return match.group(1)

        # Log the actual result structure for debugging
        self.logger.debug(f"Submit result structure: {submit_result}")
        self.logger.warning(f"Could not parse submit result, using fallback: {fallback_change_num}")

        return fallback_change_num

    def submit_p4_changes_with_date(self, description: str, change_info: Dict):
        """
        Submit changes to Perforce with admin-level date setting

        Args:
            description: The description for the P4 changelist.
            change_info: Dictionary containing Git commit details (used for date).

        Raises:
            P4Exception: If P4 commands fail during changelist creation or submission.

        Returns:
            None
        """
        if self.prompt_user_confirmation("Perforce submit"):
            try:
                if not self.dry_run:
                    # Create and submit changelist normally first
                    change_spec = {
                        'Change': 'new',
                        'Description': description,
                        'Files': []
                    }

                    opened_files = self.p4.run('opened')
                    if opened_files:
                        change = self.p4.save_change(change_spec)[0]
                        change_num = change.split()[1]

                        # Move files to changelist
                        for file_info in opened_files:
                            self.p4.run('reopen', '-c', change_num, file_info['depotFile'])

                        # Submit normally
                        submit_result = self.p4.run('submit', '-c', change_num)

                        # Parse submit result to get the actual submitted changelist number
                        submitted_change = self.parse_submit_result(submit_result, change_num)

                        # If we have date info and want to change the date
                        if change_info and 'created_at' in change_info:
                            try:
                                import datetime
                                git_date = datetime.datetime.fromisoformat(
                                    change_info['created_at'].replace('Z', '+00:00'))
                                p4_timestamp = int(git_date.timestamp())

                                # Get the changelist spec
                                changelist_spec = self.p4.run('change', '-o', str(submitted_change))[0]

                                # Update the date field
                                changelist_spec['Date'] = str(p4_timestamp)

                                # Save the modified changelist with -f flag
                                self.p4.run('change', '-f', submitted_change, '-i', changelist_spec)
                                self.logger.info(f"Updated changelist {submitted_change} date to {git_date}")

                            except P4Exception as change_error:
                                self.logger.warning(f"Could not update changelist date: {change_error}")

                        self.logger.info(f"Submitted P4 changelist {submitted_change}")
                    else:
                        self.logger.info("No files to submit to Perforce")
            except P4Exception as e:
                self.logger.error(f"Error submitting P4 changes: {e}")

        else:
            self.logger.info("Perforce submit cancelled by user")

    def prompt_user_confirmation(self, action: str) -> bool:
        """
        Prompt user for confirmation before final commit/submit

        Args:
            action: Descriptive string of the action being confirmed (e.g., "GitLab commit").

        Returns:
            bool: True if dry run or user confirms ('y'/'yes'), False otherwise.
        """
        if self.dry_run:
            return True

        response = input(f"Proceed with {action}? (y/n): ").strip().lower()
        return response in ['y', 'yes']

    def cleanup(self):
        """
        Cleanup connections and delete temporary resources

        Args:
            None

        Returns:
            None
        """
        try:
            if self.p4 and self.p4.connected():
                # Delete temporary client if it exists
                if self.temp_p4_client and not self.dry_run:
                    try:
                        self.p4.delete_client(self.temp_p4_client)
                        self.logger.info(f"Deleted temporary P4 client: {self.temp_p4_client}")
                    except P4Exception:
                        pass  # Client might not exist or already deleted

                self.p4.disconnect()
        except Exception as e:
            self.logger.error(f"Error during cleanup: {e}")

    def run(self, changelist: Optional[str] = None, commit_id: Optional[str] = None):
        """
        Main execution method

        Args:
            changelist: Perforce changelist number (for p4-to-gitlab sync).
            commit_id: GitLab commit ID (for gitlab-to-p4 sync).

        Raises:
            SystemExit: If source validation fails or an invalid sync direction is provided.

        Returns:
            None
        """
        try:
            # Pre-validation: Check if source reference exists
            self.logger.info("Validating source reference...")
            if not self.validate_source_reference(changelist=changelist, commit_id=commit_id):
                self.logger.error("Source reference validation failed. Aborting sync.")
                sys.exit(1)

            self.logger.info("Source reference validation passed. Proceeding with sync...")

            if self.sync_direction == 'p4-to-gitlab':
                self.sync_p4_to_gitlab(changelist)
            elif self.sync_direction == 'gitlab-to-p4':
                self.sync_gitlab_to_p4(commit_id)
            else:
                self.logger.error(f"Invalid sync direction: {self.sync_direction}")
                sys.exit(1)
        finally:
            self.cleanup()

def main():
    """Main function"""
    parser = argparse.ArgumentParser(
        description=f"GitForce Sync v{__version__} - Synchronize changes between GitLab and Perforce",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Sync from Perforce to GitLab (dry run)
  python gitforce_sync.py --sync-direction p4-to-gitlab --changelist 12345 --git-project-id 12345 --dry-run

  # Sync from GitLab to Perforce (stage only)
  python gitforce_sync.py --sync-direction gitlab-to-p4 --commit-id abc123 --git-project-id 12345

  # Sync from Perforce to GitLab (commit changes)
  python gitforce_sync.py --sync-direction p4-to-gitlab --changelist 12345 --git-project-id 12345 --commit
        """
    )

    parser.add_argument(
        '--sync-direction',
        required=True,
        choices=['p4-to-gitlab', 'gitlab-to-p4'],
        help='Direction of synchronization'
    )

    parser.add_argument(
        '--git-project-id',
        required=True,
        help='GitLab project ID (must be included in PROJECT_MAPPINGS .env variable)'
    )

    parser.add_argument(
        '--changelist',
        help='Perforce changelist number (required when sync-direction is p4-to-gitlab)'
    )

    parser.add_argument(
        '--commit-id',
        help='GitLab commit ID (required when sync-direction is gitlab-to-p4)'
    )

    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Show what would be done without executing commands'
    )

    parser.add_argument(
        '--commit',
        action='store_true',
        help='Enable GitLab commit and Perforce submit (overrides stage-only mode)'
    )

    args = parser.parse_args()

    # Validate required arguments based on sync direction
    if args.sync_direction == 'p4-to-gitlab' and not args.changelist:
        parser.error("--changelist is required when sync-direction is p4-to-gitlab")

    if args.sync_direction == 'gitlab-to-p4' and not args.commit_id:
        parser.error("--commit-id is required when sync-direction is gitlab-to-p4")

    # Create and run sync
    stage_only = not args.commit
    sync = GitForceSync(
        sync_direction=args.sync_direction,
        git_project_id=args.git_project_id,
        dry_run=args.dry_run,
        stage_only=stage_only,
        commit=args.commit
    )

    sync.run(changelist=args.changelist, commit_id=args.commit_id)

if __name__ == '__main__':
    main()
