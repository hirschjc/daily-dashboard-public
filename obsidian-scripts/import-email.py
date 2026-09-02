#!/usr/bin/env python3
"""
Email to Obsidian Importer
Watches a folder for .eml files and converts them to markdown notes
"""

import os
import sys
import email
from email import policy
from pathlib import Path
from datetime import datetime
import re

# Paths
WATCH_FOLDER = Path.home() / "Downloads" / "Obsidian" / "Inbox"
VAULT_PATH = Path.home() / "Downloads" / "Obsidian"
EMAIL_FOLDER = VAULT_PATH / "Reference" / "Emails"

def clean_filename(text):
    """Create safe filename from text"""
    # Remove invalid characters
    text = re.sub(r'[<>:"/\\|?*]', '', text)
    # Limit length
    return text[:100].strip()

def extract_alias_from_email(email_addr):
    """Extract Amazon alias from email address"""
    if '@amazon.com' in email_addr.lower():
        return email_addr.split('@')[0]
    return None

def parse_eml_file(eml_path):
    """Parse .eml file and extract content"""
    with open(eml_path, 'rb') as f:
        msg = email.message_from_binary_file(f, policy=policy.default)
    
    # Extract metadata
    subject = msg['subject'] or 'No Subject'
    from_addr = msg['from'] or 'Unknown'
    to_addr = msg['to'] or ''
    date_str = msg['date'] or ''
    
    # Parse date
    try:
        date_obj = email.utils.parsedate_to_datetime(date_str)
        formatted_date = date_obj.strftime('%Y-%m-%d %H:%M')
    except:
        formatted_date = date_str
    
    # Extract body
    body = ""
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain":
                body = part.get_payload(decode=True).decode('utf-8', errors='ignore')
                break
            elif part.get_content_type() == "text/html" and not body:
                # Fallback to HTML if no plain text
                body = part.get_payload(decode=True).decode('utf-8', errors='ignore')
    else:
        body = msg.get_payload(decode=True).decode('utf-8', errors='ignore')
    
    return {
        'subject': subject,
        'from': from_addr,
        'to': to_addr,
        'date': formatted_date,
        'body': body.strip()
    }

def create_markdown_note(email_data):
    """Create markdown note from email data"""
    # Extract alias if Amazon email
    from_alias = extract_alias_from_email(email_data['from'])
    
    # Build frontmatter
    frontmatter = f"""---
type: email
from: {email_data['from']}
to: {email_data['to']}
date: {email_data['date']}
subject: {email_data['subject']}
"""
    
    if from_alias:
        frontmatter += f"from_alias: {from_alias}\n"
    
    frontmatter += "---\n\n"
    
    # Build content
    content = f"# {email_data['subject']}\n\n"
    content += f"**From:** {email_data['from']}\n"
    content += f"**Date:** {email_data['date']}\n\n"
    content += "---\n\n"
    content += email_data['body']
    
    return frontmatter + content

def process_eml_file(eml_path):
    """Process a single .eml file"""
    print(f"Processing: {eml_path.name}")
    
    try:
        # Parse email
        email_data = parse_eml_file(eml_path)
        
        # Create markdown
        markdown_content = create_markdown_note(email_data)
        
        # Create filename
        date_prefix = datetime.now().strftime('%Y-%m-%d')
        safe_subject = clean_filename(email_data['subject'])
        filename = f"{date_prefix} - {safe_subject}.md"
        
        # Ensure email folder exists
        EMAIL_FOLDER.mkdir(parents=True, exist_ok=True)
        
        # Write file
        output_path = EMAIL_FOLDER / filename
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(markdown_content)
        
        print(f"✅ Created: {output_path.relative_to(VAULT_PATH)}")
        
        # Delete original .eml file
        eml_path.unlink()
        print(f"🗑️  Deleted: {eml_path.name}")
        
        return True
    
    except Exception as e:
        print(f"❌ Error processing {eml_path.name}: {e}")
        return False

def main():
    """Main entry point"""
    # Ensure watch folder exists
    WATCH_FOLDER.mkdir(parents=True, exist_ok=True)
    
    print(f"📧 Email Importer")
    print(f"Watching: {WATCH_FOLDER}")
    print(f"Output: {EMAIL_FOLDER.relative_to(VAULT_PATH)}")
    print()
    
    # Find all .eml files
    eml_files = list(WATCH_FOLDER.glob("*.eml"))
    
    if not eml_files:
        print("No .eml files found")
        return
    
    print(f"Found {len(eml_files)} email(s)")
    print()
    
    # Process each file
    success_count = 0
    for eml_file in eml_files:
        if process_eml_file(eml_file):
            success_count += 1
        print()
    
    print(f"✅ Processed {success_count}/{len(eml_files)} emails")

if __name__ == "__main__":
    main()
