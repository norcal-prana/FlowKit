# 🛠️ FlowKit

**FlowKit** is a centralized collection of command-line utilities, scripts, and small applications designed to automate recurring development, DevOps, and data workflow tasks. It functions as a versatile toolkit for managing and accelerating engineering and design processes.

Each tool is maintained in its own dedicated sub-directory and includes platform-specific setup and detailed usage documentation.

---

## 🎯 Tools and Utilities Index

| Tool Name | Directory | Description | Status |
| :--- | :--- | :--- | :--- |
| **GitForce Sync** | [`GitForce-Sync/`](./GitForce-Sync) | Facilitates bi-directional synchronization of file changes between **GitLab** commits and **Perforce (P4)** changelists. | **Active** |
| **Smartsheet Exporter** | [`smartsheet-exporter/`](./smartsheet-exporter) | Exports Smartsheet sheets to Excel format and automatically uploads them to Box folders with version management. | **Active** |

---

## 🚀 Getting Started

To use any tool in this repository, you should clone the entire repository and follow the setup instructions provided within the specific tool's directory.

### 📁 Project Structure

```
FlowKit/
├── GitForce-Sync/
│   ├── gitforce_sync.py
│   ├── setup_gitforce_env.sh
│   ├── setup_gitforce_env.ps1
│   ├── requirements.txt
│   └── README.md  <-- Detailed setup and usage instructions for GitForce Sync
├── smartsheet-exporter/
│   ├── smartsheet_exporter.py
│   ├── requirements.txt
│   └── README.md  <-- Detailed setup and usage instructions for Smartsheet Exporter
├── .gitignore
└── README.md    <-- THIS FILE (Index/TOC)
```

### 🔧 Setup Instructions

1.  **Clone the repository:**
    ```bash
    git clone [Your Repository URL]
    cd FlowKit
    ```
2.  **Navigate to the desired tool:**
    ```bash
    cd GitForce-Sync
    # or
    cd smartsheet-exporter
    ```
3.  **Follow the local `README.md`:** Each tool directory contains a **`README.md`** file with platform-specific installation, dependency setup, and usage examples.

---

## 🤝 Contribution

While this repository primarily hosts personal workflow tools, feature suggestions and bug reports are welcome via GitHub Issues.

---

## 🤖 LLM Assistance Note

Most of the code in this repository was created with the assistance of an LLM. While it has been thoroughly reviewed, tested, and works as expected in my environment, there is no guarantee that it will behave appropriately in yours.

---

## 📄 License

This project is licensed under the **MIT License**. See the [LICENSE](LICENSE) file for details.
