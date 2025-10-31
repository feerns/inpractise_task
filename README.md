# Data Engineer InPractise Taks

## Running Locally
To run the project locally, follow these steps:
1. Clone the repository
2. Navigate to the project directory
3. Install the required dependencies using `pip install -r requirements.txt` or `uv sync` if you are using `uv`
4. Run the script using `python extract_toc.py` or `uv run extract_toc.py` if you are using `uv`
   1. The script will use the URLS defined in constants.py, if you need to use different URLS, you can either:
      1. Modify the constants.py file directly
      2. Or pass the list of URLS when running the script like so (giving example using python command, but uv command works as well):
      ```bash
      python extract_toc.py --urls "url1 url2 url3"
       ```
5. The jsons will be outputted on the command line and saved under the `results_jsons` folder in the root of the project

### Dependencies
- These are listed in the pyproject.toml file, or in the requirements.txt file
- The project is based on Python 3.10, as specified in the .python-version and pyproject.toml files
- `datamodel-code-generator` package was used to generate the Pydantic models from the example JSON structure provided
   - This was a one-off use and is not required to run the project

## Project Logic
This project is using the following tools:
- `requests` to fetch the HTML content of the provided URLs
- `BeautifulSoup` from the `bs4` package to parse the HTML and extract the Table of Contents (TOC)
- `pydantic` to define data models for the TOC structure and validate the extracted data
- `lxml` to convert the TOC data into XML format

The script will take in a list of URLs, in order to fetch the data.
First, we will extract the CIK and Accesssion Number from the url, using regex. These will be used to get the filing data from the SEC API.
Using the API for these datapoints, will help us ensure data quality and accuracy.
For getting the filling data, we first try to fetch the data from the recent filings, if we don't find it there, we will try to fetch it from the 'paginated' filings.

Once we have the filing data, we will parse the HTML content to extract the Table of Contents (TOC).
For this, we use BeautifulSoup + lxml to navigate the HTML structure and locate the TOC section.
These tools allow us to efficiently parse and manipulate the HTML content.
When parsing the HTM, we mainly look for certain keywords, tags, sections, and classes that are commonly used to denote the TOC in SEC filings.

After extracting the ToC data, we will assess (QA) the completeness of the data, by a heuristic approach.
For this, I have assumed the importance of each section and assigned them scores, to compute a completeness score.

Finally, we group all data into a final model, as specified in the task description and json schema provided.

Throughout the run of the script, we use Pydantic models to validate the data at each step of the process.
This helps us to ensure that the incoming data is in the expected format, structured correctly, and meets the defined constraints.
If any data fails validation, an error will be raised, making aware of potential issues early in the process.

The decision of using a single User-Agent for all requests and having the script run synchronously was made to keep the implementation simple and straightforward.
The load of this script is expected to be low, so it wasn't necessary to add complexity with asynchronous requests, proxies rotation, etc.

Teh output of the script is both printed on the command line and saved as JSON files in the `results_jsons` folder.

## Possible Improvements and Next Steps
- Implement asynchronous requests to improve performance when processing a large number of URLs.
- Error handling, logging and retries
- Implement unit tests and integration tests to ensure the reliability of the code.
- Improve the scraping logic to be more adaptable to different HTML structures and edge cases.
- Experiment with LLM-Powered Scraping, with libraries like crawl4ai
- Investigate the possibility of using pydantic-xml for XML serialization
- Containerize the application using Docker for easier deployment and scalability
- 
