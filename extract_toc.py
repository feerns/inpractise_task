import argparse
import os

import requests
import time
import json
from bs4 import BeautifulSoup

from constants import RATE_LIMIT_DELAY_SECONDS, USER_AGENT, ACCEPTED_ENCODINGS, URLS_TO_PROCESS, OUTPUT_DIR
from data_qa import DataQA
from helpers import parse_url_for_ids
from models import InPractiseModel, Counts
from api_connector import SECAPIConnector
from web_scraper import TocParser


def process_single_filing(session: requests.Session, url: str) -> InPractiseModel:
    """
    Orchestrates the full processing for a single 10-K URL
    using the HYBRID (API + HTML) approach.
    """
    # parse CIK and Accession numbers from URL
    cik, formatted_accession_number = parse_url_for_ids(url)

    # get filing metadata from SEC API
    connector = SECAPIConnector(session)
    filing_model = connector.get_filing_metadata(cik, formatted_accession_number, url)

    # fetch the HTML content while complying with rate limits
    session.headers.update({'Accept-Encoding': ACCEPTED_ENCODINGS})
    time.sleep(RATE_LIMIT_DELAY_SECONDS)
    response = session.get(url)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, 'xml')

    # parse ToC
    parser = TocParser(soup, url)
    toc_model = parser.parse()

    notes_count = parser.count_notes()

    counter_model = Counts.model_validate({
        "notes": notes_count,
        "tables": parser.table_count + (1 if notes_count > 0 else 0),
    })

    qa_agent = DataQA(toc_data=toc_model, counts=counter_model)
    qa_data = qa_agent.validate_data()

    return InPractiseModel(
        filing=filing_model,
        toc=toc_model,
        qa=qa_data,
    )


def process_filing_urls(urls: list[str]) -> list[InPractiseModel]:
    """
    Main function to process a list of URLs,
    managing the session and rate limiting.
    """
    results = []

    with requests.Session() as session:
        session.headers.update({'User-Agent': USER_AGENT})

        for url in urls:
            try:
                time.sleep(RATE_LIMIT_DELAY_SECONDS)

                single_result = process_single_filing(session, url)
                results.append(single_result)

            except requests.exceptions.RequestException as e:
                print(f"HTTP Error processing {url}: {e}")
                results.append({"error": str(e), "url": url})
            except Exception as e:
                print(f"General Error processing {url}: {e}")
                results.append({"error": str(e), "url": url})

    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Process SEC filing URLs to extract Table of Contents."
    )
    parser.add_argument(
        '--urls',
        nargs='+',
        help="Optional: One or more SEC filing URLs to process."
    )
    args = parser.parse_args()

    urls_to_process = URLS_TO_PROCESS if not args.urls else args.urls

    all_results: list[InPractiseModel] = process_filing_urls(urls_to_process)

    for result in all_results:
        json_output = json.dumps(result.model_dump(), indent=2)

        ticker = result.filing.ticker
        filename = f"{ticker}_toc.json"
        filepath = os.path.join(OUTPUT_DIR, filename)

        print(json_output)

        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(json_output)
        except IOError as e:
            print(f"File write error for {ticker}: {e}")
