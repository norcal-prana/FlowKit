#!/usr/bin/env python3
"""
Smartsheet to Box Exporter

This script exports Smartsheet sheets to Excel format and uploads them to Box folders.
It supports both direct HTTP export and temporary file methods, with automatic version
management for existing files.

Features:
- Export Smartsheet sheets to Excel (.xlsx) format
- Upload to Box with automatic file versioning
- Optional date appending to filenames (YYYY-MM format)
- Support for both Box Developer Token and OAuth 2.0 authentication
- SSL verification bypass for non-production environments

Usage:
    python smartsheet_exporter.py --sheet-id <sheet_id> --box-folder-id <folder_id> [--append-date]

Environment Variables:
    SMARTSHEET_TOKEN - Smartsheet API token
    BOX_DEVELOPER_TOKEN - Box developer token (for testing)
    BOX_CLIENT_ID - Box application client ID (for OAuth)
    BOX_CLIENT_SECRET - Box application client secret (for OAuth)
    BOX_ENTERPRISE_ID - Box enterprise ID (for OAuth)
    APP_ENV - Application environment (set to 'production' to enable SSL verification)

Examples:
    # Export and upload without date
    python smartsheet_exporter.py -s 7kXm9QwPzHgJ3fRvY5nTbCpL8xVqWdGh2ZjKsN4X -b 892456731042
    
    # Export and upload with date appended
    python smartsheet_exporter.py -s 7kXm9QwPzHgJ3fRvY5nTbCpL8xVqWdGh2ZjKsN4X -b 892456731042 --append-date
"""

import io
import os
import sys
import argparse
import tempfile
import requests
import smartsheet
from datetime import datetime
from dotenv import load_dotenv

# Load environment first to check APP_ENV
if os.getenv('APP_ENV') != 'production':
    load_dotenv()

# Conditionally disable SSL verification (only for non-production)
if os.getenv('APP_ENV') != 'production':
    import ssl
    import urllib3
    ssl._create_default_https_context = ssl._create_unverified_context
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    
    # Monkey-patch requests to disable SSL verification
    original_request = requests.Session.request
    def patched_request(self, *args, **kwargs):
        kwargs['verify'] = False
        return original_request(self, *args, **kwargs)
    requests.Session.request = patched_request
else:
    import urllib3

# Box SDK
from box_sdk_gen import BoxDeveloperTokenAuth, BoxClient, BoxCCGAuth, CCGConfig

class SmartsheetToBoxExporter:
    def __init__(self):
        """
        Initialize the exporter with API credentials

        .env variables:
            smartsheet_token (str): Smartsheet API token
            box_developer_token (str): Box developer token
            box_client_id (str): Box application client ID
            box_client_secret (str): Box application client secret
            box_enterprise_id (str): Box access token
        """
        # Initialize Smartsheet client
        print("✅ Setting up Smartsheet client...")
        try:
            self.smartsheet_token = os.getenv('SMARTSHEET_TOKEN')
            self.smartsheet_client = smartsheet.Smartsheet(self.smartsheet_token)
            print(f"✅ Smartsheet client authenticated successfully")
        except Exception as e:
            raise Exception(f"Failed to authenticate with Smartsheet: {e}")

        # Initialize Box client
        self.box_client = self.setup_box_client()

    def setup_box_client(self):
        """Create and return authenticated Box client"""
        
        # Disable SSL verification globally for requests library (only in non-production)
        if os.getenv('APP_ENV') != 'production':
            os.environ['REQUESTS_CA_BUNDLE'] = ''
            os.environ['CURL_CA_BUNDLE'] = ''
        
        print("✅ Setting up Box client...")
        try:

            # Check for developer token first (for testing)
            developer_token = os.getenv('BOX_DEVELOPER_TOKEN')
            if developer_token:
                print("\tUsing Developer Token authentication...")
                auth = BoxDeveloperTokenAuth(token=developer_token)
            else:
                # Use OAuth 2.0 Client Credentials Grant
                print("\tUsing OAuth 2.0 Client Credentials Grant authentication...")
                client_id = os.getenv('BOX_CLIENT_ID')
                client_secret = os.getenv('BOX_CLIENT_SECRET')
                enterprise_id = os.getenv('BOX_ENTERPRISE_ID')

                if not all([client_id, client_secret, enterprise_id]):
                    raise ValueError("BOX_CLIENT_ID, BOX_CLIENT_SECRET, and BOX_ENTERPRISE_ID must be set")

                ccg_config = CCGConfig(
                    client_id=client_id,
                    client_secret=client_secret,
                    enterprise_id=enterprise_id,
                )
                
                auth = BoxCCGAuth(config=ccg_config)

            # Now create the client
            box_client = BoxClient(auth=auth)
            
            # Disable SSL verification on the client's underlying session (only in non-production)
            if os.getenv('APP_ENV') != 'production':
                try:
                    if hasattr(box_client, '_network_session'):
                        ns = box_client._network_session
                        if hasattr(ns, '_session'):
                            ns._session.verify = False
                        elif hasattr(ns, 'session'):
                            ns.session.verify = False
                            
                    if hasattr(auth, '_network_session'):
                        ns = auth._network_session
                        if hasattr(ns, '_session'):
                            ns._session.verify = False
                        elif hasattr(ns, 'session'):
                            ns.session.verify = False
                except Exception as e:
                    print(f"Note: Could not patch SSL settings: {e}")

            print(f"✅ Box client authenticated successfully")
            return box_client
        except Exception as e:
            raise Exception(f"Failed to authenticate with Box: {e}")

    def export_smartsheet_to_excel(self, sheet_id):
        """
        Export a Smartsheet to Excel format using temporary directory
        """
        try:
            # Get the sheet to retrieve its name
            sheet = self.smartsheet_client.Sheets.get_sheet(sheet_id)
            sheet_name = sheet.name

            # Create a temporary directory for the Excel export
            temp_dir = tempfile.mkdtemp()
            print(f"Created temp directory: {temp_dir}")

            # Export sheet as Excel to temporary file
            local_sheet = self.smartsheet_client.Sheets.get_sheet_as_excel(sheet_id, temp_dir)
            temp_path = os.path.join(local_sheet.download_directory, local_sheet.filename)
            print(f"File downloaded successfully to: {temp_path}")

            # Read the file content
            with open(temp_path, 'rb') as f:
                excel_content = f.read()

            print(f"Successfully exported Smartsheet '{sheet_name}' to Excel format")
            return excel_content, sheet_name

        except Exception as e:
            print(f"Error exporting Smartsheet: {str(e)}")
            raise

    def export_smartsheet_to_excel_direct(self, sheet_id):
        """
        Alternative method using direct HTTP request
        """
        try:
            # Get the sheet to retrieve its name
            sheet = self.smartsheet_client.Sheets.get_sheet(sheet_id)
            sheet_name = sheet.name

            # Direct API call to export as Excel
            url = f"https://api.smartsheet.com/2.0/sheets/{sheet_id}"
            headers = {
                'Authorization': f'Bearer {self.smartsheet_token}',
                'Accept': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            }

            response = requests.get(url, headers=headers)
            response.raise_for_status()

            print(f"Successfully exported Smartsheet '{sheet_name}' to Excel format (direct method)")
            return response.content, sheet_name

        except Exception as e:
            print(f"Error exporting Smartsheet (direct method): {str(e)}")
            raise

    def find_file_id_in_folder(self, filename, box_folder_id):
        """Helper to find a file's ID by exact name in a specific folder."""
        print(f"Listing items in folder ID {box_folder_id}...")
        try:
            # Use get_folder_items, which is a direct listing, not a search
            items = self.box_client.folders.get_folder_items(folder_id=box_folder_id)
            
            if items.entries:
                for item in items.entries:
                    # Check for a file with the exact name
                    if item.type == 'file' and item.name == filename:
                        print(f"Found existing file with ID: {item.id}")
                        return item.id
            
            print("No existing file found with that exact name.")
            return None
        except Exception as e:
            print(f"Warning: Could not list folder items: {e}. Will attempt new upload.")
            return None

    def upload_to_box(self, file_content, filename, box_folder_id='0'):
        """
        Upload file content to Box folder.
        If a file with the same name exists, it will be overwritten.

        Args:
            file_content (bytes): File content to upload
            filename (str): Name for the uploaded file
            box_folder_id (str): Box folder ID (default is root folder '0')

        Returns:
            dict: Information about the uploaded file
        """
        try:
            # Create a file-like object from bytes
            file_stream = io.BytesIO(file_content)

            existing_file_id = self.find_file_id_in_folder(filename, box_folder_id)
            if existing_file_id:
                print(f"Uploading new version for file ID: {existing_file_id}...")

                # The 'attributes' argument is required.
                # We MUST provide the 'name' here, even if it's not changing,
                # so the SDK can correctly build the multipart request.
                file_version_attributes = {
                    'name': filename
                }

                # Upload new content to the existing file ID
                uploaded_file = self.box_client.uploads.upload_file_version(
                    file_id=existing_file_id,
                    file=file_stream,
                    attributes=file_version_attributes
                )
                
                # For file version uploads, the response structure is different
                # It returns a Files object with entries
                if hasattr(uploaded_file, 'entries') and uploaded_file.entries:
                    uploaded_file_details = uploaded_file.entries[0]
                else:
                    # Fallback if the structure is different
                    uploaded_file_details = uploaded_file
                    
                print(f"Successfully uploaded new version of '{filename}' (ID: {uploaded_file_details.id})")
                
            else:
                # --- Original logic: Upload as new file ---
                print(f"Uploading '{filename}' as a new file...")
                file_attributes = {
                    'name': filename,
                    'parent': {'id': box_folder_id}
                }
                uploaded_file = self.box_client.uploads.upload_file(
                    file=file_stream,
                    attributes=file_attributes
                )
                
                # The SDK returns a 'Files' object, which is a collection.
                # The actual file details are in the first item of the 'entries' list.
                if not uploaded_file.entries:
                    raise Exception("Upload succeeded but no file details were returned from Box.")
                
                uploaded_file_details = uploaded_file.entries[0]
                print(f"Successfully uploaded new file '{filename}' to Box folder (ID: {box_folder_id})")

            print(f"Successfully processed file. Final ID: {uploaded_file_details.id}, Name: {uploaded_file_details.name}")

            return {
                'file_id': uploaded_file_details.id,
                'file_name': uploaded_file_details.name,
                'upload_time': datetime.now().isoformat()
            }

        except Exception as e:
            print(f"Error uploading to Box: {str(e)}")
            raise

    def export_and_upload(self, sheet_id, box_folder_id='0', custom_filename=None, append_date=False, use_direct_method=False):
        """
        Complete workflow: export Smartsheet and upload to Box
        
        Args:
            sheet_id (str): Smartsheet ID to export
            box_folder_id (str): Box folder ID for upload
            custom_filename (str): Optional custom filename
            append_date (bool): Append current month/year in YYYY-MM format
            use_direct_method (bool): Use direct HTTP export method
        """
        try:
            # Choose export method
            if use_direct_method:
                excel_content, sheet_name = self.export_smartsheet_to_excel_direct(sheet_id)
            else:
                excel_content, sheet_name = self.export_smartsheet_to_excel(sheet_id)

            # Generate filename
            if custom_filename:
                base_filename = custom_filename if not custom_filename.endswith('.xlsx') else custom_filename[:-5]
            else:
                base_filename = sheet_name
            
            # Append date if requested
            if append_date:
                current_date = datetime.now().strftime('%Y-%m')
                filename = f"{base_filename}_{current_date}.xlsx"
            else:
                filename = f"{base_filename}.xlsx"

            # Upload to Box
            upload_info = self.upload_to_box(excel_content, filename, box_folder_id)

            print(f"Complete! Smartsheet exported and uploaded as '{filename}'")
            return upload_info

        except Exception as e:
            print(f"Error in export and upload process: {str(e)}")
            raise

def main():
    """
    Main function to export Smartsheet to Box
    
    Usage:
        python smartsheet_exporter.py --sheet-id <id> --box-folder-id <id> [--append-date] 
    """
    parser = argparse.ArgumentParser(
        description='Export Smartsheet to Box folder as Excel file',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
Examples:
  No date appended:
    python smartsheet_exporter.py --sheet-id <id> --box-folder-id <id>
  
  With date appended:
    python smartsheet_exporter.py --sheet-id <id> --box-folder-id <id> --append-date
  
  Short form with date:
    python smartsheet_exporter.py -s <id> -b <id> -d
'''
    )
    
    parser.add_argument(
        '--sheet-id', '-s',
        required=True,
        help='Smartsheet ID (from the sheet URL, e.g., 7kXm9QwPzHgJ3fRvY5nTbCpL8xVqWdGh2ZjKsN4X)'
    )
    
    parser.add_argument(
        '--box-folder-id', '-b',
        required=True,
        help='Box folder ID where the file will be uploaded (e.g., 892456731042)'
    )
    
    parser.add_argument(
        '--append-date', '-d',
        action='store_true',
        default=False,
        help='Append current month and year to filename in YYYY-MM format (e.g., Report_2025-12.xlsx)'
    )
    
    args = parser.parse_args()
    
    sheet_id = args.sheet_id
    box_folder_id = args.box_folder_id
    append_date = args.append_date
    
    print(f"Sheet ID: {sheet_id}")
    print(f"Box Folder ID: {box_folder_id}")
    print(f"Append Date: {append_date}\n")

    try:
        # Create exporter instance (credentials loaded from .env)
        exporter = SmartsheetToBoxExporter()

        # Export and upload - try direct method if temp file method fails
        try:
            result = exporter.export_and_upload(
                sheet_id=sheet_id,
                box_folder_id=box_folder_id,
                append_date=append_date,
                use_direct_method=False  # Try temp file method first
            )
        except Exception as e:
            print(f"Temp file method failed: {e}")
            print("Trying direct HTTP method...")
            result = exporter.export_and_upload(
                sheet_id=sheet_id,
                box_folder_id=box_folder_id,
                append_date=append_date,
                use_direct_method=True  # Fallback to direct method
            )

        print("\nUpload Details:")
        print(f"File ID: {result['file_id']}")
        print(f"File Name: {result['file_name']}")
        print(f"Upload Time: {result['upload_time']}")
    
    except Exception as e:
        print(f"Script failed: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    main()
