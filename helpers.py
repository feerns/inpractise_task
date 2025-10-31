import re


def parse_url_for_ids(url: str) -> tuple[str, str]:
    """
    Parses a standard SEC HTML URL to extract the CIK and Accession Number.

    :param url: The SEC filing URL
    :return: A tuple of (CIK, Accession Number with dashes, Accession Number without dashes)
    """
    # Regex to find CIK and Accession number in the URL
    match = re.search(r'/data/(\d+)/(\d+)/', url)
    if not match:
        raise ValueError(f"Could not parse CIK and Accession Number from URL: {url}")

    cik = match.group(1).zfill(10)
    accession_no_dashes = match.group(2)

    # Re-create accession number with dashes from the one without dashes
    formatted_accession_number = f"{accession_no_dashes[:10]}-{accession_no_dashes[10:12]}-{accession_no_dashes[12:]}"

    return cik, formatted_accession_number