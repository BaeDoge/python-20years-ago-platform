# 20years-ago

[한국어 문서](README.ko.md)

20years-ago collects historical materials from twenty years before a target date, validates date and source metadata, and renders editorial card-news images. The project is designed around a local-first workflow using Internet Archive, Wikimedia Commons, CSV imports, and two LLM roles for classification and editorial review.

The default target date is calculated in Korea Standard Time (KST), twenty calendar years before the current date.

## Features

- Collects historical records from Internet Archive and images from Wikimedia Commons.
- Runs source searches in parallel so one unavailable provider does not stop the other.
- Imports CSV research lists, including common Korean spreadsheet encodings.
- Separates event date, publication date, and date accuracy.
- Uses writer and reviewer LLMs to classify pending records and review card-news drafts.
- Requires date evidence and a supported image licence before using collected images.
- Revises drafts based on review feedback before rendering.
- Produces portrait PNG cards at 1080 × 1350 pixels.
- Stores source links, image credits, and licence information in sources.json.

## Categories

| Code | Category |
| --- | --- |
| history | History and events |
| music | Music |
| entertainment | TV and entertainment |
| sports | Sports |
| technology | Technology and IT |
| lifestyle | Lifestyle and trends |

## Workflow

~~~text
Collect records and image candidates
              |
              v
Import and deduplicate source metadata
              |
              v
Classify pending dates with two LLM roles
              |
              v
Select records and licence-eligible images
              |
              v
Draft a multi-card story
              |
              v
Independent review and revision
              |
              v
Render approved PNG cards and sources.json
              |
              v
Review the final output
~~~

## Requirements

- Windows 10/11 or another Python-supported desktop environment
- Python 3.11 to 3.13
- uv
- An OpenAI-compatible chat-completion endpoint, such as OmniRoute
- Internet access to the enabled research sources
- A Korean-capable font for card rendering

## Installation

Clone the repository and install the application with development dependencies:

~~~powershell
git clone https://github.com/BaeDoge/python-20years-ago-platform.git
cd python-20years-ago-platform
uv sync --extra dev
~~~

Create a local environment file:

~~~powershell
Copy-Item .env.example .env
~~~

Configure the writer and reviewer endpoints. Example for a local OmniRoute instance:

~~~dotenv
OMNIROUTE_API_KEY=your_omniroute_api_key

LLM_BASE_URL=http://127.0.0.1:20128/v1
LLM_MODEL=your_writer_model_id

REVIEW_LLM_BASE_URL=http://127.0.0.1:20128/v1
REVIEW_LLM_MODEL=your_reviewer_model_id
~~~

The writer and reviewer can use different model IDs. Use the exact model or Combo IDs exposed by the configured endpoint.

## Run

Start the interactive menu:

~~~powershell
uv run main.py
~~~

The menu provides:

1. Automatic card-news creation for a selected date and category.
2. Source collection from Internet Archive and Wikimedia Commons.
3. Opening the final card-news output folder.
4. Writer and reviewer model connection checks.
5. External source connection diagnostics for TLS, proxy, and network access.

The default target date is shown when the menu starts. You can select one category or all categories during automatic creation.

## Date validation

The pipeline distinguishes the date a historical event occurred from the date a source was published.

| Accuracy | Meaning |
| --- | --- |
| EXACT | The source supports an event date that matches the target date |
| PERIOD | The target date falls within a supported date range |
| YEAR_ONLY | Only the year is known |
| PENDING | The date still needs verification |
| UNKNOWN | Available metadata does not establish a usable date |

Records with conflicting or insufficient date evidence are held for review. A publication date is not automatically treated as the event date. The two LLM roles classify pending metadata in batches; the models do not independently browse every original URL, so final source and wording review remains important.

## Sources and CSV import

The automatic workflow searches Internet Archive and Wikimedia Commons using category-specific search terms. Either source can be disabled through ENABLE_INTERNET_ARCHIVE in .env.

CSV files can be placed in data/inbox using one file per category:

~~~text
data/inbox/
  history.csv
  music.csv
  entertainment.csv
  sports.csv
  technology.csv
  lifestyle.csv
~~~

The automatic workflow imports the CSV for each selected category. Imported dates are not automatically accepted as verified dates; records enter the date-review process.

## Image licensing and date checks

The initial automatic image allowlist accepts:

- Public Domain
- CC0
- CC BY
- CC BY-SA

Non-commercial, no-derivatives, GFDL, and unknown licences are not automatically accepted.

For automatic image downloads, the pipeline requires the EXIF DateTimeOriginal date to match the target date. A generic file modification or export timestamp is not treated as the capture date. Image subject, relevance, attribution, and licence details should still be reviewed with the final cards.

## Configuration

The main settings are documented in .env.example.

| Variable | Purpose |
| --- | --- |
| OMNIROUTE_API_KEY | Shared API key for the writer and reviewer unless overridden |
| LLM_BASE_URL, LLM_MODEL | Writer endpoint and model |
| REVIEW_LLM_BASE_URL, REVIEW_LLM_MODEL | Reviewer endpoint and model |
| ENABLE_INTERNET_ARCHIVE | Enables or disables Internet Archive collection |
| SOURCE_SSL_VERIFY | Enables HTTPS certificate verification; keep true by default |
| TWENTY_YEARS_USE_SYSTEM_CERT_STORE | Uses the operating system certificate store |
| REQUESTS_CA_BUNDLE | Optional path to a trusted corporate CA bundle |
| HTTPS_PROXY, HTTP_PROXY | Optional network proxy settings |
| FONT_PATH | Path to a Korean-capable font |
| DATA_DIR, DB_PATH | Data directory and SQLite database path |
| COMMONS_USER_AGENT | Wikimedia Commons API user-agent identification |

If a company network uses TLS inspection, use the trusted CA certificate provided by the organisation rather than disabling certificate verification. SOURCE_SSL_VERIFY=false skips server certificate checks and should only be considered in a controlled environment.

## Output

The project stores the database, imported records, image assets, and rendered cards under data/.

~~~text
data/
  20years.db
  inbox/
  images/
  cards/
    YYYY-MM-DD/
      category/
        01.png
        02.png
        ...
        sources.json
~~~

Each card-news folder contains the rendered PNG files and a sources.json file with source records, image attribution, and licence information.

## Development and tests

Run the test suite with:

~~~powershell
uv run pytest
~~~

The tests cover date handling, CSV import, deduplication, licence filtering, and editorial validation.

## Current scope

The current application focuses on collection, date classification, editorial review, and local PNG generation. The interactive web administration site, Threads auto-publishing, and ComfyUI video generation are separate future capabilities and are not part of this repository's current workflow.

## License

See the repository's LICENSE file, if present, for applicable terms.
