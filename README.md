# AI-Powered Funding Intelligence: Screening Task

This repository contains the completed screening task for the **AI-Powered Funding Intelligence** GSoC 2026 project (HumanAI Foundation).

## Overview
This script is a modular, automated pipeline that ingests a Funding Opportunity Announcement (FOA) from the National Science Foundation (NSF), normalizes the unstructured HTML into a strict schema, applies deterministic rule-based semantic tags using a controlled ontology, and exports the data to JSON and CSV formats.

## Features
* **Robust Ingestion:** Uses `requests` with custom headers to fetch target URLs.
* **Structured Extraction:** Utilizes `BeautifulSoup4` and Regex to handle inconsistent government HTML, extracting specific fields including the generation of dynamic FOA IDs (via `uuid`) if missing.
* **Data Normalization:** Parses plain-text string dates and converts them into strict ISO formats (`YYYY-MM-DD`).
* **Semantic Tagging:** Implements a multi-tiered dictionary ontology (Research Domains, Methods, Populations, Themes) to evaluate and append accurate semantic tags.
* **Reproducible Output:** Automatically generates `foa.json` and `foa.csv` into a targeted output directory.

## Setup Instructions

1. **Clone the repository and enter the directory:**
   ```bash
   git clone https://github.com/yours-truly-anshika/issr-foa-scraper
   cd issr-foa-scraper
   ```

2. **Create and activate a virtual environment:**
   ```bash
   python -m venv venv
   # Windows: venv\Scripts\activate
   # Mac/Linux: source venv/bin/activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

## Usage

Run the pipeline via the CLI by passing a target FOA URL and an output directory:
 
   ```bash
   python main.py --url "https://www.nsf.gov/funding/opportunities/nqni-national-quantum-nanotechnology-infrastructure/nsf26-505/solicitation" --out_dir ./out
   ```

## Future Roadmap (GSoC Proposal)

If selected, this pipeline can be upgraded from deterministic rule-based tagging to an embedding-based approach using `sentence-transformers`, with extended ingestion modules for Grants.gov APIs and NIH databases.