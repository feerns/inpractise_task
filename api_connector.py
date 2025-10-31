import time
from typing import Any

import requests

from constants import RATE_LIMIT_DELAY_SECONDS
from models import Filing


class SECAPIConnector:
    """
    A connector class to interact with the SEC API.

    """
    def __init__(self, session: requests.Session):
        self.session = session
        self.base_url = "https://data.sec.gov/"

    def get_filing_metadata(self, cik: str, target_accession: str, url: str) -> Filing:
        """
        Use the SEC API to get Filing metadata for a given CI

        :param cik: The CIK of the company
        :param target_accession: The exact accession number we want metadata for
        :param url: The SEC filing URL (for reference)
        :return: A dictionary with the Filing metadata
        """

        api_url = f"https://data.sec.gov/submissions/CIK{cik}.json"

        response = self.session.get(api_url)
        response.raise_for_status()
        data = response.json()

        filing_metadata = None

        # Try to find our accession number in the 'recent' filings first
        recent_filings = data['filings']['recent']

        for i, acc_num in enumerate(recent_filings['accessionNumber']):
            if acc_num == target_accession:
                print("Found metadata in 'filings.recent' (fast path).")
                filing_metadata = {
                    'filing_date': recent_filings['filingDate'][i],
                    'period_end': recent_filings['reportDate'][i],
                    'form': recent_filings['form'][i],
                }
                # Stop searching once found
                break

        if not filing_metadata:
            filing_metadata = self._search_filing_metadata_paginated(target_accession, data)

        if not filing_metadata:
            raise ValueError(f"Could not find metadata for {target_accession} in API.")

        # return the Filing metadata
        return Filing.model_validate({
            'company': data['name'],
            'ticker': data['tickers'][0] if data['tickers'] else 'N/A',
            'cik': cik,
            'accession_number': target_accession,
            'period_end': filing_metadata['period_end'],
            'filing_date': filing_metadata['filing_date'],
            'sec_html_url': url,
        })

    def _search_filing_metadata_paginated(self,target_accession: str, data: dict[str, Any]):
        paginated_files = data['filings']['files']

        for file_info in paginated_files:
            file_name = file_info['name']
            paginated_url = f"https://data.sec.gov/submissions/{file_name}"

            # Be cautious of rate limits
            time.sleep(RATE_LIMIT_DELAY_SECONDS)

            r_page = self.session.get(paginated_url)
            r_page.raise_for_status()
            page_data = r_page.json()

            for filing_list in page_data:
                if filing_list[0] == target_accession:
                    print(f"Found metadata in {file_name}.")
                    return {
                        'filing_date': filing_list[1],
                        'period_end': filing_list[2],
                        'form': filing_list[3],
                    }
        return None