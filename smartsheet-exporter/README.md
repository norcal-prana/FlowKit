# Smartsheet to Box Exporter

A Python utility that exports Smartsheet sheets to Excel format and automatically uploads them to Box folders with version management.

## Features

- **Export Smartsheet to Excel**: Converts Smartsheet sheets to `.xlsx` format
- **Automatic Upload to Box**: Uploads exported files to specified Box folders
- **Version Management**: Automatically creates new versions when uploading files with existing names
- **Date Stamping**: Optional date appending to filenames in `YYYY-MM` format
- **Dual Export Methods**: Supports both temporary file and direct HTTP export approaches
- **Flexible Authentication**: Works with Box Developer Tokens or OAuth 2.0 Client Credentials
- **Environment-Aware**: Configurable SSL verification based on environment

## Requirements

- Python 3.7+
- Smartsheet API access
- Box API access (Developer Token or OAuth credentials)

## Installation

1. Clone the repository or download the script

2. Install required Python packages:
```bash
pip install -r requirements.txt
```

3. Create a `.env` file in the same directory with your credentials:
```env
# Smartsheet Configuration
SMARTSHEET_TOKEN=your_smartsheet_api_token

# Box Configuration (Choose one authentication method)
# Option 1: Developer Token (for testing)
BOX_DEVELOPER_TOKEN=your_box_developer_token

# Option 2: OAuth 2.0 Client Credentials (for production)
BOX_CLIENT_ID=your_box_client_id
BOX_CLIENT_SECRET=your_box_client_secret
BOX_ENTERPRISE_ID=your_box_enterprise_id

# Environment Configuration
APP_ENV=development  # Set to 'production' to enable SSL verification
```

## Usage

### Basic Command Structure

```bash
python smartsheet_exporter.py --sheet-id <sheet_id> --box-folder-id <folder_id> [options]
```

### Command-Line Arguments

| Argument | Short | Required | Description |
|----------|-------|----------|-------------|
| `--sheet-id` | `-s` | Yes | Smartsheet ID from the sheet URL |
| `--box-folder-id` | `-b` | Yes | Box folder ID where file will be uploaded |
| `--append-date` | `-d` | No | Append current month/year to filename (YYYY-MM format) |

### Examples

**Export without date appending:**
```bash
python smartsheet_exporter.py --sheet-id 7kXm9QwPzHgJ3fRvY5nTbCpL8xVqWdGh2ZjKsN4X --box-folder-id 892456731042
```

**Export with date appending:**
```bash
python smartsheet_exporter.py --sheet-id 7kXm9QwPzHgJ3fRvY5nTbCpL8xVqWdGh2ZjKsN4X --box-folder-id 892456731042 --append-date
```
This will create a file named: `SheetName_2025-12.xlsx`

**Using short form:**
```bash
python smartsheet_exporter.py -s 7kXm9QwPzHgJ3fRvY5nTbCpL8xVqWdGh2ZjKsN4X -b 892456731042 -d
```

## Finding IDs

### Smartsheet ID
1. Open your Smartsheet in a browser
2. Look at the URL: `https://app.smartsheet.com/sheets/[SHEET_ID]`
3. Copy the long alphanumeric string after `/sheets/`

### Box Folder ID
1. Open the Box folder in a browser
2. Look at the URL: `https://app.box.com/folder/[FOLDER_ID]`
3. Copy the numeric string after `/folder/`

## Authentication Methods

### Developer Token (Testing/Development)
Simplest method for testing. Set `BOX_DEVELOPER_TOKEN` in your `.env` file.

**Note:** Developer tokens expire after 60 minutes.

### OAuth 2.0 Client Credentials (Production)
Recommended for production use. Requires:
- `BOX_CLIENT_ID`
- `BOX_CLIENT_SECRET`
- `BOX_ENTERPRISE_ID`

## How It Works

1. **Authentication**: Connects to Smartsheet and Box APIs using credentials from `.env`
2. **Export**: Downloads the Smartsheet as an Excel file (tries temp file method, falls back to direct HTTP)
3. **Check Existing**: Searches the target Box folder for files with the same name
4. **Upload**: 
   - If file exists: Uploads as a new version (preserving file ID)
   - If new: Creates a new file in the folder
5. **Confirmation**: Returns file details and upload timestamp

## File Versioning

When uploading a file that already exists in the target Box folder:
- The script automatically detects the existing file by exact name match
- Creates a new version instead of a duplicate file
- Preserves the file ID and all previous versions
- Maintains version history in Box

## Environment Configuration

### Development Mode (Default)
```env
APP_ENV=development
```
- Disables SSL verification for internal networks
- Loads credentials from `.env` file

### Production Mode
```env
APP_ENV=production
```
- Enforces SSL verification
- Requires valid SSL certificates

## Error Handling

The script includes comprehensive error handling:
- Authentication failures are caught and reported clearly
- Export failures trigger fallback to alternative method
- Upload errors provide detailed error messages
- All errors exit with status code 1

## Output

Successful execution provides:
```
✅ Setting up Smartsheet client...
✅ Smartsheet client authenticated successfully
✅ Setting up Box client...
✅ Box client authenticated successfully
Created temp directory: C:\Users\...\tmp\...
File downloaded successfully to: C:\Users\...\SheetName.xlsx
Successfully exported Smartsheet 'SheetName' to Excel format
Listing items in folder ID 892456731042...
Found existing file with ID: 123456789
Uploading new version for file ID: 123456789...
Successfully uploaded new version of 'SheetName.xlsx' (ID: 123456789)
Successfully processed file. Final ID: 123456789, Name: SheetName.xlsx
Complete! Smartsheet exported and uploaded as 'SheetName.xlsx'

Upload Details:
File ID: 123456789
File Name: SheetName.xlsx
Upload Time: 2025-12-09T10:30:45.123456
```

## Troubleshooting

### SSL Certificate Errors
If you encounter SSL certificate errors in a corporate environment:
```env
APP_ENV=development
```

### "Module not found" Errors
Install required packages:
```bash
pip install smartsheet-python-sdk box-sdk-gen python-dotenv requests
```

### Authentication Failures
- Verify your tokens/credentials in `.env` are correct and not expired
- Ensure the `.env` file is in the same directory as the script
- Check that you have the necessary permissions in Smartsheet and Box

### File Not Found in Folder
- Verify the Box folder ID is correct
- Ensure you have access to the specified folder
- Check that the folder exists and is not archived

## License

See the LICENSE file in the repository root for licensing information.

## Support

For issues or questions, please refer to the main FlowKit repository documentation.
