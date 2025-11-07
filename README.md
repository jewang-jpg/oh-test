# RSS Pipe

A simple RSS feed aggregator that filters items by topic and generates markdown summaries.

## Features

- Fetches from multiple RSS feeds (Wikipedia Current Events, arXiv recent, Nature news)
- Filters items from the last N days by topic (case-insensitive)
- Deduplicates by URL and title
- Generates markdown summary with date/title/link snippets
- Includes offline test mode for development

## Installation

```bash
pip install -r requirements.txt
```

## Usage

### Basic Usage

```bash
python -m rss_pipe --topic "artificial intelligence" --days 30
```

### Custom Output File

```bash
python -m rss_pipe --topic "climate change" --days 7 --output climate_summary.md
```

### Offline Test Mode

```bash
python -m rss_pipe --topic "test" --offline
```

## Command Line Options

- `--topic`: Topic to search for in RSS feed items (required)
- `--days`: Number of days to look back (default: 30)
- `--output`: Output file for markdown summary (default: summary.md)
- `--offline`: Use offline test mode with samples.jsonl

## RSS Feeds

The tool fetches from these RSS feeds:

1. **Wikipedia Current Events**: Recent news and events
2. **arXiv Recent Submissions**: Latest research papers
3. **Nature News**: Science news and research updates
4. **BBC Science**: Science and technology news
5. **Reuters Science**: Science and technology news

## Output Format

The generated markdown file includes:

- Summary header with search parameters
- Grouped items by date
- Each item shows: title, source, and link
- Duplicate removal by URL and title similarity

## Constraints

- Maximum 5 RSS feeds
- Maximum 10 items per feed
- 5-second timeout per request
- Simple retry with exponential backoff
- Uses only HTTP GET requests (no web scraping)

## Development

The project includes an offline test mode that uses `samples.jsonl` for testing when network access is unavailable.
