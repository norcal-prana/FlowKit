#!/bin/bash
##########################################################################################
# GitForce Sync Environment Setup Script for Linux
# This script installs all prerequisites and configures the environment
# for running the GitForce Sync Python script on Linux systems.

# Make the script executable
# chmod +x setup_gitforce_env.sh

# Run basic setup
# ./setup_gitforce_env.sh

# Custom Options
# Install to a specific directory
# ./setup_gitforce_env.sh --project-path /opt/GitForceSync

# Skip specific installations
# ./setup_gitforce_env.sh --skip-python --skip-git

# Show help
# ./setup_gitforce_env.sh --help

# After Setup
# Activate the environment
# source activate_env.sh
##########################################################################################

set -e  # Exit on any error

# Default values
PROJECT_PATH="${HOME}/GitForceSync"
SKIP_PYTHON=false
SKIP_GIT=false
SKIP_PERFORCE=false
PYTHON_CMD="python3"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

print_header() {
    echo -e "${CYAN}$1${NC}"
}

# Function to check if command exists
command_exists() {
    command -v "$1" >/dev/null 2>&1
}

# Function to detect Linux distribution
detect_distro() {
    if [ -f /etc/os-release ]; then
        . /etc/os-release
        DISTRO=$ID
        VERSION=$VERSION_ID
    elif command_exists lsb_release; then
        DISTRO=$(lsb_release -si | tr '[:upper:]' '[:lower:]')
        VERSION=$(lsb_release -sr)
    else
        DISTRO="unknown"
        VERSION="unknown"
    fi

    print_status "Detected distribution: $DISTRO $VERSION"
}

# Function to install Python
install_python() {
    if command_exists python3; then
        PYTHON_VERSION=$(python3 --version 2>&1 | awk '{print $2}')
        print_status "Python found: $PYTHON_VERSION"

        # Check if version is 3.8 or higher
        if python3 -c "import sys; exit(0 if sys.version_info >= (3, 8) else 1)" 2>/dev/null; then
            print_status "Python version is sufficient"
            return 0
        else
            print_warning "Python version is too old. Need Python 3.8 or higher."
        fi
    fi

    print_status "Installing Python 3..."

    case $DISTRO in
        ubuntu|debian)
            sudo apt update
            sudo apt install -y python3 python3-pip python3-venv python3-dev
            ;;
        centos|rhel|rocky|almalinux)
            if command_exists dnf; then
                sudo dnf install -y python3 python3-pip python3-devel
            else
                sudo yum install -y python3 python3-pip python3-devel
            fi
            ;;
        fedora)
            sudo dnf install -y python3 python3-pip python3-devel
            ;;
        opensuse*|suse)
            sudo zypper install -y python3 python3-pip python3-devel
            ;;
        arch|manjaro)
            sudo pacman -S --noconfirm python python-pip
            ;;
        alpine)
            sudo apk add --no-cache python3 python3-dev py3-pip
            ;;
        *)
            print_error "Unsupported distribution for automatic Python installation: $DISTRO"
            print_error "Please install Python 3.8+ manually"
            return 1
            ;;
    esac

    # Verify installation
    if command_exists python3; then
        PYTHON_VERSION=$(python3 --version 2>&1 | awk '{print $2}')
        print_status "Python installed successfully: $PYTHON_VERSION"
    else
        print_error "Python installation failed"
        return 1
    fi
}

# Function to install Git
install_git() {
    if command_exists git; then
        GIT_VERSION=$(git --version | awk '{print $3}')
        print_status "Git found: $GIT_VERSION"
        return 0
    fi

    print_status "Installing Git..."

    case $DISTRO in
        ubuntu|debian)
            sudo apt update
            sudo apt install -y git
            ;;
        centos|rhel|rocky|almalinux)
            if command_exists dnf; then
                sudo dnf install -y git
            else
                sudo yum install -y git
            fi
            ;;
        fedora)
            sudo dnf install -y git
            ;;
        opensuse*|suse)
            sudo zypper install -y git
            ;;
        arch|manjaro)
            sudo pacman -S --noconfirm git
            ;;
        alpine)
            sudo apk add --no-cache git
            ;;
        *)
            print_error "Unsupported distribution for automatic Git installation: $DISTRO"
            print_error "Please install Git manually"
            return 1
            ;;
    esac

    # Verify installation
    if command_exists git; then
        GIT_VERSION=$(git --version | awk '{print $3}')
        print_status "Git installed successfully: $GIT_VERSION"
    else
        print_error "Git installation failed"
        return 1
    fi
}

# Function to install Perforce
install_perforce() {
    if command_exists p4; then
        P4_VERSION=$(p4 -V 2>/dev/null | head -1 || echo "Perforce CLI")
        print_status "Perforce found: $P4_VERSION"
        return 0
    fi

    print_status "Installing Perforce Command Line Tools..."

    case $DISTRO in
        ubuntu|debian)
            # Add Perforce repository
            wget -qO - https://package.perforce.com/perforce.pubkey | sudo apt-key add -
            echo "deb http://package.perforce.com/apt/ubuntu/ $(lsb_release -cs) release" | sudo tee /etc/apt/sources.list.d/perforce.list
            sudo apt update
            sudo apt install -y helix-cli
            ;;
        centos|rhel|rocky|almalinux)
            # Add Perforce repository
            sudo rpm --import https://package.perforce.com/perforce.pubkey

            if [ "$VERSION" == "8" ] || [ "${VERSION%%.*}" == "8" ]; then
                REPO_VERSION="8"
            else
                REPO_VERSION="7"
            fi

            sudo wget "https://package.perforce.com/yum/rhel/$REPO_VERSION/x86_64/perforce.repo" -O /etc/yum.repos.d/perforce.repo

            if command_exists dnf; then
                sudo dnf install -y helix-cli
            else
                sudo yum install -y helix-cli
            fi
            ;;
        fedora)
            # Use CentOS 8 repo for Fedora
            sudo rpm --import https://package.perforce.com/perforce.pubkey
            sudo wget "https://package.perforce.com/yum/rhel/8/x86_64/perforce.repo" -O /etc/yum.repos.d/perforce.repo
            sudo dnf install -y helix-cli
            ;;
        *)
            print_warning "Automatic Perforce installation not supported for $DISTRO"
            print_warning "Please install Perforce Command Line Client manually from:"
            print_warning "https://www.perforce.com/downloads/helix-command-line-client-p4"
            return 1
            ;;
    esac

    # Verify installation
    if command_exists p4; then
        P4_VERSION=$(p4 -V 2>/dev/null | head -1 || echo "Perforce CLI installed")
        print_status "Perforce installed successfully: $P4_VERSION"
    else
        print_error "Perforce installation may have failed, but continuing..."
    fi
}

# Function to show usage
show_usage() {
    cat << EOF
Usage: $0 [OPTIONS]

Options:
    -p, --project-path PATH     Set project directory (default: ~/GitForceSync)
    --skip-python              Skip Python installation
    --skip-git                 Skip Git installation
    --skip-perforce            Skip Perforce installation
    -h, --help                 Show this help message

Examples:
    $0                                    # Basic setup
    $0 -p /opt/GitForceSync              # Custom project path
    $0 --skip-python --skip-git          # Skip Python and Git installation
EOF
}

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        -p|--project-path)
            PROJECT_PATH="$2"
            shift 2
            ;;
        --skip-python)
            SKIP_PYTHON=true
            shift
            ;;
        --skip-git)
            SKIP_GIT=true
            shift
            ;;
        --skip-perforce)
            SKIP_PERFORCE=true
            shift
            ;;
        -h|--help)
            show_usage
            exit 0
            ;;
        *)
            print_error "Unknown option: $1"
            show_usage
            exit 1
            ;;
    esac
done

# Main setup process
main() {
    print_header "=== GitForce Sync Environment Setup for Linux ==="
    print_status "Project Path: $PROJECT_PATH"

    # Detect distribution
    detect_distro

    # Check if running as root
    if [ "$EUID" -eq 0 ]; then
        print_warning "Running as root. This is not recommended for development environments."
        read -p "Continue anyway? (y/N): " -n 1 -r
        echo
        if [[ ! $REPLY =~ ^[Yy]$ ]]; then
            print_status "Exiting..."
            exit 1
        fi
    fi

    # Create project directory
    print_status "Creating project directory..."
    mkdir -p "$PROJECT_PATH"
    cd "$PROJECT_PATH"
    print_status "Created and changed to directory: $PROJECT_PATH"

    # Install components
    if [ "$SKIP_PYTHON" = false ]; then
        install_python
    fi

    if [ "$SKIP_GIT" = false ]; then
        install_git
    fi

    if [ "$SKIP_PERFORCE" = false ]; then
        install_perforce
    fi

    # Create Python virtual environment
    print_status "Setting up Python virtual environment..."

    if [ -d "venv" ]; then
        print_status "Virtual environment already exists"
    else
        $PYTHON_CMD -m venv venv
        if [ $? -eq 0 ]; then
            print_status "Virtual environment created successfully"
        else
            print_error "Failed to create virtual environment"
            exit 1
        fi
    fi

    # Activate virtual environment
    print_status "Activating virtual environment..."
    source venv/bin/activate

    # Upgrade pip
    print_status "Upgrading pip..."
    pip install --upgrade pip

    # Create requirements.txt
    print_status "Creating requirements.txt..."
    cat > requirements.txt << 'EOF'
python-gitlab>=3.0.0
p4python>=2021.1
python-dotenv>=0.19.0
virtualenv
EOF
    print_status "Created requirements.txt"

    # Install Python dependencies
    print_status "Installing Python dependencies..."
    pip install -r requirements.txt

    if [ $? -eq 0 ]; then
        print_status "Python dependencies installed successfully"
    else
        print_error "Failed to install some Python dependencies"
        print_warning "You may need to install additional system packages"
    fi

    # Create sample .env file
    print_status "Creating sample .env file..."
    if [ ! -f ".env" ]; then
        cat > .env << 'EOF'
# Git Configuration
GITLAB_URL=https://<gitlab_url>
GITLAB_TOKEN=<gitlab_token>
GITLAB_PROJECT_ID=<gitlab_project_id>

# Perforce Configuration
P4_PORT=perforce:1666
P4_USER=<p4_user>
P4_CLIENT=<p4_client>
P4_DEPOT_PATH=<p4_depot_path>
P4_WORKSPACE=<p4_workspace>

# Optional Settings
#EXCLUDE_PATTERNS=*.log,*.tmp,*.cache
EOF
        print_status "Created sample .env file - PLEASE EDIT WITH YOUR SETTINGS"
    else
        print_warning ".env file already exists - not overwriting"
    fi

    # Create environment activation script
    print_status "Creating environment activation script..."
    cat > activate_env.sh << EOF
#!/bin/bash
# GitForce Sync Environment Activation Script

echo "Activating GitForce Sync environment..."

# Change to project directory
cd "$PROJECT_PATH"

# Activate virtual environment
if [ -f "venv/bin/activate" ]; then
    source venv/bin/activate
    echo "Virtual environment activated"
else
    echo "Virtual environment not found!"
    exit 1
fi

# Check P4 login status
echo "Checking Perforce login status..."
if p4 login -s >/dev/null 2>&1; then
    echo "Perforce login is valid"
else
    echo "Perforce login required. Run: p4 login"
fi

echo ""
echo "Environment ready! You can now run:"
echo "python gitforce_sync.py --sync-direction p4-to-gitlab --changelist 12345 --git-project-id 12345 --dry-run"
EOF

    chmod +x activate_env.sh
    print_status "Created activate_env.sh script"

    # Create helper scripts directory
    print_status "Creating helper scripts..."
    mkdir -p helpers

    # Create test connectivity script
    cat > helpers/test_connectivity.sh << 'EOF'
#!/bin/bash
# Test GitForce Sync Connectivity

echo "=== Testing GitForce Sync Connectivity ==="

# Load environment variables
if [ -f ".env" ]; then
    export $(grep -v '^#' .env | xargs)
    echo "Environment variables loaded"
else
    echo ".env file not found!"
    exit 1
fi

# Test GitLab connectivity
echo ""
echo "Testing GitLab connectivity..."
GITLAB_PROJECT_ID=$(echo "$PROJECT_MAPPINGS" | cut -d':' -f1)
if command -v curl >/dev/null 2>&1; then
    if curl -s -H "PRIVATE-TOKEN: $GITLAB_TOKEN" "$GITLAB_URL/api/v4/projects/$GITLAB_PROJECT_ID" >/dev/null; then
        echo "GitLab API accessible"
    else
        echo "GitLab API not accessible"
    fi
else
    echo "curl not available for GitLab API test"
fi

# Test GitLab repository access
echo ""
echo "Testing GitLab repository access..."
if [ -f ".env" ]; then
    # Load environment variables
    export $(grep -v '^#' .env | xargs)
    echo "Environment variables loaded"
else
    echo ".env file not found!"
    exit 1
fi

if [ -n "$GITLAB_URL" ] && [ -n "$GITLAB_TOKEN" ] && [ -n "$GITLAB_PROJECT_ID" ]; then
    # Test GitLab API connectivity
    API_URL="${GITLAB_URL%/}/api/v4/projects/$GITLAB_PROJECT_ID"
    echo "Testing GitLab API connection to: $API_URL"

    # Use curl to test API access
    if command -v curl >/dev/null 2>&1; then
        HTTP_RESPONSE=$(curl -s -w "HTTPSTATUS:%{http_code}" \
            -H "PRIVATE-TOKEN: $GITLAB_TOKEN" \
            -H "Content-Type: application/json" \
            "$API_URL")

        HTTP_BODY=$(echo $HTTP_RESPONSE | sed -E 's/HTTPSTATUS\:[0-9]{3}$//')
        HTTP_STATUS=$(echo $HTTP_RESPONSE | tr -d '\n' | sed -E 's/.*HTTPSTATUS:([0-9]{3})$/\1/')

        case $HTTP_STATUS in
            200)
                echo "GitLab API accessible"

                # Extract project information using basic text processing
                PROJECT_NAME=$(echo "$HTTP_BODY" | grep -o '"name":"[^"]*"' | cut -d'"' -f4)
                DEFAULT_BRANCH=$(echo "$HTTP_BODY" | grep -o '"default_branch":"[^"]*"' | cut -d'"' -f4)
                HTTP_URL=$(echo "$HTTP_BODY" | grep -o '"http_url_to_repo":"[^"]*"' | cut -d'"' -f4)

                if [ -n "$PROJECT_NAME" ]; then
                    echo "Project: $PROJECT_NAME"
                fi
                if [ -n "$DEFAULT_BRANCH" ]; then
                    echo "Default Branch: $DEFAULT_BRANCH"
                fi

                # Test Git repository clone access
                if [ -n "$HTTP_URL" ]; then
                    echo "Testing Git repository clone access..."

                    # Create authenticated URL
                    CLONE_URL_WITH_TOKEN=$(echo "$HTTP_URL" | sed "s|https://|https://oauth2:${GITLAB_TOKEN}@|")

                    # Test git ls-remote
                    if git ls-remote "$CLONE_URL_WITH_TOKEN" HEAD >/dev/null 2>&1; then
                        echo "Git repository clone access verified"
                    else
                        echo "Git repository clone access failed"
                    fi
                fi
                ;;
            401)
                echo "GitLab API authentication failed - check GITLAB_TOKEN"
                ;;
            403)
                echo "GitLab API access forbidden - check token permissions"
                ;;
            404)
                echo "GitLab project not found - check GITLAB_PROJECT_ID"
                ;;
            *)
                echo "GitLab API request failed with status code: $HTTP_STATUS"
                ;;
        esac
    else
        echo "curl not available for GitLab API test"

        # Fallback: try direct git access
        echo "Attempting direct Git repository test..."
        REPO_URL="${GITLAB_URL%/}/$GITLAB_PROJECT_ID.git"
        CLONE_URL_WITH_TOKEN=$(echo "$REPO_URL" | sed "s|https://|https://oauth2:${GITLAB_TOKEN}@|")

        if git ls-remote "$CLONE_URL_WITH_TOKEN" HEAD >/dev/null 2>&1; then
            echo "Git repository accessible via OAuth2 token"
            echo "Repository URL: $REPO_URL"
        else
            echo "Git repository access failed"
            echo "Check your GITLAB_TOKEN permissions"
        fi
    fi
else
    MISSING_VARS=""
    [ -z "$GITLAB_URL" ] && MISSING_VARS="$MISSING_VARS GITLAB_URL"
    [ -z "$GITLAB_TOKEN" ] && MISSING_VARS="$MISSING_VARS GITLAB_TOKEN"
    [ -z "$GITLAB_PROJECT_ID" ] && MISSING_VARS="$MISSING_VARS GITLAB_PROJECT_ID"

    echo "Missing GitLab environment variables:$MISSING_VARS"
fi

# Test Perforce connectivity
echo ""
echo "Testing Perforce connectivity..."
if p4 info >/dev/null 2>&1; then
    echo "Perforce server accessible"

    # Test login
    if p4 login -s >/dev/null 2>&1; then
        echo "Perforce login is valid"
    else
        echo "Perforce login required"
    fi
else
    echo "Perforce server not accessible"
fi

echo ""
echo "Connectivity test completed"
EOF

    chmod +x helpers/test_connectivity.sh

    # Create systemd service template
    print_status "Creating systemd service template..."
    mkdir -p systemd

    cat > systemd/gitforce-sync.service << EOF
[Unit]
Description=GitForce Sync Service
After=network.target

[Service]
Type=oneshot
User=$USER
WorkingDirectory=$PROJECT_PATH
Environment=PATH=$PROJECT_PATH/venv/bin:/usr/local/bin:/usr/bin:/bin
ExecStart=$PROJECT_PATH/venv/bin/python gitforce_sync.py --sync-direction p4-to-gitlab --commit
StandardOutput=append:/var/log/gitforce-sync.log
StandardError=append:/var/log/gitforce-sync.log

[Install]
WantedBy=multi-user.target
EOF

    cat > systemd/gitforce-sync.timer << 'EOF'
[Unit]
Description=Run GitForce Sync Daily
Requires=gitforce-sync.service

[Timer]
OnCalendar=daily
Persistent=true

[Install]
WantedBy=timers.target
EOF

    print_status "Created systemd service templates in systemd/ directory"

    # Create cron example
    cat > cron_example.txt << 'EOF'
# Example cron entries for GitForce Sync
# Edit with: crontab -e

# Sync from Perforce to GitLab every morning at 8 AM (weekdays)
0 8 * * 1-5 cd ~/GitForceSync && source venv/bin/activate && python gitforce_sync.py --sync-direction p4-to-gitlab --commit >> ~/gitforce-sync.log 2>&1

# Sync from GitLab to Perforce every evening at 6 PM (weekdays)
0 18 * * 1-5 cd ~/GitForceSync && source venv/bin/activate && python gitforce_sync.py --sync-direction gitlab-to-p4 --commit >> ~/gitforce-sync.log 2>&1
EOF

    # Final summary
    print_header ""
    print_header "=== Setup Complete ==="
    print_status "Project directory: $PROJECT_PATH"
    print_header ""
    print_header "Next steps:"
    echo "1. Change to the project directory: cd $PROJECT_PATH"
    echo "2. Edit the .env file with your actual configuration"
    echo "3. Copy your gitforce_sync.py script to this directory"
    echo "4. Run: source activate_env.sh to activate the environment"
    echo "5. Run: p4 login (if not already logged in)"
    echo "6. Test connectivity: ./helpers/test_connectivity.sh"
    echo "7. Run your sync script with desired options"
    print_header ""
    print_header "Example usage:"
    echo "### Dry Run (recommended first)"
    echo "python gitforce_sync.py --sync-direction p4-to-gitlab --changelist 12345 --git-project-id 12345 --dry-run"
    print_header ""
    echo "### Stage Only (default behavior)"
    echo "python gitforce_sync.py --sync-direction gitlab-to-p4 --commit-id abc123def456 --git-project-id 12345"
    print_header ""
    echo "### Full Sync with Commit"
    echo "python gitforce_sync.py --sync-direction p4-to-gitlab --changelist 12345 --git-project-id 12345 --commit"
    print_header ""
    print_header "For automation:"
    echo "- Cron: See cron_example.txt"
    echo "- Systemd: See systemd/ directory"
    print_header ""
    print_status "Setup completed successfully!"
}

# Run main function
main "$@"
