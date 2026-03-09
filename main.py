import argparse
import sys
import logging
import requests
import re
import uuid
import json
import csv
from bs4 import BeautifulSoup
from pathlib import Path
from datetime import datetime

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)

def setup_cli() -> argparse.ArgumentParser:
    """Configures and returns the command-line argument parser."""
    parser = argparse.ArgumentParser(
        description="Ingest a FOA URL, extract fields, apply semantic tags, and output to JSON/CSV.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter # Shows default values in --help
    )
    
    parser.add_argument(
        "--url",
        type=str,
        required=True,
        help="The URL of the FOA (Grants.gov or NSF) to ingest."
    )
    
    parser.add_argument(
        "--out_dir",
        type=str,
        default="./out",
        help="Directory to save the output files (foa.json, foa.csv)."
    )
    
    return parser

def scrape_foa_data(url: str) -> dict:
    """Fetches the HTML from the URL and extracts key fields using BeautifulSoup and Regex."""
    logging.info(f"Fetching HTML from: {url}")
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    
    try:
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
    except requests.exceptions.RequestException as e:
        logging.error(f"Failed to fetch the URL: {e}")
        sys.exit(1)
        
    logging.info("HTML fetched successfully. Extracting fields...")
    soup = BeautifulSoup(response.text, 'html.parser')
    
    # Extract all text from the page, cleaning up extra whitespace
    page_text = soup.get_text(separator=' ', strip=True)
    page_title = soup.title.string if soup.title else "No Title Found"
    
    # Initialize our schema with default values
    foa_data = {
        "foa_id": "TBD",
        "title": "TBD",
        "agency": "National Science Foundation (NSF)", # Hardcoded since we know the source
        "open_date": "TBD",
        "close_date": "TBD",
        "eligibility": "TBD",
        "description": "TBD",
        "award_range": "TBD",
        "source_url": url,
        "tags": []
    }

    # --- EXTRACTION LOGIC ---

    # 1. FOA ID & Title (With UUID fallback!)
    # Look for the pattern "NSF XX-XXX" in the page title
    id_match = re.search(r'NSF\s+\d{2}-\d{3,4}', page_title)
    if id_match:
        foa_data["foa_id"] = id_match.group(0)
        # Clean the title by removing the ID and the website suffix
        clean_title = page_title.replace(foa_data["foa_id"], "").split("|")[0].strip(": ")
        foa_data["title"] = clean_title
    else:
        # Fallback to generating a UUID if no ID is found
        foa_data["foa_id"] = f"gen-{uuid.uuid4().hex[:8]}"
        foa_data["title"] = page_title.split("|")[0].strip()

    # 2. Description (Advanced Heading-Based DOM Traversal)
    # Instead of regex on raw text, we find the specific HTML header and grab the sibling elements
    synopsis_header = soup.find(lambda tag: tag.name in ['strong', 'h2', 'h3', 'span'] and 'Synopsis of Program:' in tag.get_text())
    
    if synopsis_header:
        description_text = ""
        # Traverse the HTML tree until we hit the next major section
        for sibling in synopsis_header.find_next_siblings():
            if sibling.name in ['h2', 'h3'] or (sibling.name == 'strong' and 'Award Information' in sibling.get_text()):
                break
            description_text += sibling.get_text(separator=' ', strip=True) + " "
        foa_data["description"] = description_text.strip()[:500] + "..."
    else:
        # Fallback to our original regex if the DOM structure is completely broken
        synopsis_match = re.search(r'Synopsis of Program:(.*?)(?=Cognizant Program Officer\(s\):|Award Information)', page_text, re.IGNORECASE)
        if synopsis_match:
            foa_data["description"] = synopsis_match.group(1).strip()[:500] + "..."

    # 3. Close Date (Parsing to ISO Format)
    # Look for deadline dates formatted like "October 24, 2023"
    deadline_match = re.search(r'(January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},\s+\d{4}', page_text)
    if deadline_match:
        raw_date = deadline_match.group(0)
        try:
            # Convert "October 24, 2023" to a Python datetime object, then format to ISO "2023-10-24"
            parsed_date = datetime.strptime(raw_date, "%B %d, %Y")
            foa_data["close_date"] = parsed_date.strftime("%Y-%m-%d")
        except ValueError:
            pass # Keep as TBD if parsing fails

    # 4. Award Range
    award_match = re.search(r'Anticipated Funding Amount:(.*?)(?=Estimated Number of Awards|Eligibility)', page_text, re.IGNORECASE)
    if award_match:
        foa_data["award_range"] = award_match.group(1).strip()[:100] # Keep it concise

    # 5. Eligibility Text
    eligibility_match = re.search(r'Who May Submit Proposals:(.*?)(?=Who May Serve as PI|Limit on Number of Proposals|Anticipated Funding)', page_text, re.IGNORECASE)
    if eligibility_match:
        foa_data["eligibility"] = eligibility_match.group(1).strip()[:200] + "..." 
    else:
        # Fallback if standard headers are missing
        eligibility_fallback = re.search(r'Eligibility Information(.*?)((?:[A-Z][a-z]+ ){2,})', page_text)
        if eligibility_fallback:
            foa_data["eligibility"] = eligibility_fallback.group(1).strip()[:200] + "..."
    # Print the extracted data to the terminal so we can verify it worked
    logging.info(f"Extracted Data: {foa_data}")
    
    return foa_data

def apply_tags(foa_data: dict) -> dict:
    """Applies deterministic rule-based semantic tags based on a controlled ontology."""
    logging.info("Applying rule-based semantic tags...")
    
    # Controlled Ontology mapped to project requirements
    ontology = {
        "Research Domains": {
            "Computer Science": ["computing", "software", "hardware", "cyberinfrastructure", "algorithms"],
            "Environmental Science": ["climate", "environment", "sustainability", "ecology"]
        },
        "Methods/Approaches": {
            "Machine Learning": ["ai", "machine learning", "artificial intelligence", "neural networks"],
            "Data Analysis": ["data science", "analytics", "statistics"]
        },
        "Populations": {
            "Students": ["student", "undergraduate", "graduate", "postdoctoral"],
            "Early Career Researchers": ["early career", "tenure-track", "new investigator"]
        },
        "Sponsor Themes": {
            "Core Research": ["core program", "foundations", "fundamental research"],
            "Infrastructure": ["facilities", "equipment", "cyberinfrastructure"]
        }
    }
    
    text_to_search = (foa_data.get("title", "") + " " + foa_data.get("description", "")).lower()
    tags = set()
    
    # Rule-based tag matching
    for category, subcategories in ontology.items():
        for tag, keywords in subcategories.items():
            for keyword in keywords:
                if keyword.lower() in text_to_search:
                    tags.add(tag) # Add the specific tag (e.g., "Computer Science")
                    break
    
    foa_data["tags"] = list(tags)
    logging.info(f"Tags applied: {foa_data['tags']}")
    
    return foa_data

def export_data(foa_data: dict, out_dir: Path):
    """Saves the extracted data to JSON and CSV formats."""
    logging.info("Exporting data to JSON and CSV...")
    
    json_path = out_dir / "foa.json"
    csv_path = out_dir / "foa.csv"
    
    # 1. Export JSON
    try:
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump([foa_data], f, indent=4) 
        logging.info(f"Successfully saved {json_path}")
    except Exception as e:
        logging.error(f"Failed to save JSON: {e}")
        
    # 2. Export CSV
    try:
        with open(csv_path, 'w', encoding='utf-8', newline='') as f:
            csv_data = foa_data.copy()
            # Convert list of tags to a single string for the CSV column
            csv_data["tags"] = "; ".join(csv_data["tags"]) 
            
            writer = csv.DictWriter(f, fieldnames=csv_data.keys())
            writer.writeheader()
            writer.writerow(csv_data)
        logging.info(f"Successfully saved {csv_path}")
    except Exception as e:
        logging.error(f"Failed to save CSV: {e}")

def main():
    # 1. Parse arguments
    parser = setup_cli()
    args = parser.parse_args()

    url = args.url
    out_dir = Path(args.out_dir) # Use pathlib for robust, cross-platform path handling

    # 2. Ensure the output directory exists
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        logging.info(f"Output directory verified: {out_dir.resolve()}")
    except Exception as e:
        logging.error(f"Failed to create output directory '{out_dir}': {e}")
        sys.exit(1) # Exit with an error code

    # 3. Begin the pipeline
    logging.info(f"Starting FOA ingestion pipeline for: {url}")

    foa_record = scrape_foa_data(url)
    foa_record = apply_tags(foa_record)
    export_data(foa_record, out_dir)

    logging.info("Pipeline completed successfully.")

if __name__ == "__main__":
    main()