#!/usr/bin/env python3
"""
RSS Pipe Core - Main functionality for RSS feed aggregation and filtering.
"""

import json
import time
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Set, Optional
from dataclasses import dataclass, asdict
from urllib.parse import urlparse
import re

import requests
import feedparser
from dateutil import parser as date_parser


# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


@dataclass
class RSSItem:
    """Represents a single RSS feed item."""
    title: str
    link: str
    description: str
    published: str
    source: str
    
    def to_dict(self) -> Dict:
        """Convert to dictionary for JSON serialization."""
        return asdict(self)


class RSSFetcher:
    """Handles fetching and parsing RSS feeds with retry logic."""
    
    # RSS feed URLs - limited to 5 feeds as per constraints
    FEEDS = {
        'wikipedia': 'https://en.wikipedia.org/w/api.php?action=featuredfeed&feed=onthisday&feedformat=rss',
        'arxiv': 'http://rss.arxiv.org/rss/cs.AI',  # AI category for relevance
        'nature': 'https://www.nature.com/nature.rss',
        'bbc_science': 'http://feeds.bbci.co.uk/news/science_and_environment/rss.xml',
        'cnn_tech': 'http://rss.cnn.com/rss/edition_technology.rss'  # Alternative to Reuters
    }
    
    def __init__(self, timeout: int = 5, max_retries: int = 3):
        """Initialize RSS fetcher with timeout and retry settings."""
        self.timeout = timeout
        self.max_retries = max_retries
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'RSS-Pipe/1.0 (Educational Use)'
        })
    
    def fetch_feed(self, url: str, source_name: str, max_items: int = 10) -> List[RSSItem]:
        """Fetch and parse a single RSS feed with retry logic."""
        for attempt in range(self.max_retries):
            try:
                logger.info(f"Fetching {source_name} (attempt {attempt + 1})")
                
                response = self.session.get(url, timeout=self.timeout)
                response.raise_for_status()
                
                # Parse RSS feed
                feed = feedparser.parse(response.content)
                
                if feed.bozo and feed.bozo_exception:
                    logger.warning(f"Feed parsing warning for {source_name}: {feed.bozo_exception}")
                
                items = []
                for entry in feed.entries[:max_items]:  # Limit to max_items
                    try:
                        # Extract published date
                        published = self._extract_date(entry)
                        
                        # Extract description/summary
                        description = ""
                        if hasattr(entry, 'summary'):
                            description = entry.summary
                        elif hasattr(entry, 'description'):
                            description = entry.description
                        
                        # Clean HTML tags from description
                        description = self._clean_html(description)
                        
                        item = RSSItem(
                            title=entry.title if hasattr(entry, 'title') else 'No title',
                            link=entry.link if hasattr(entry, 'link') else '',
                            description=description,
                            published=published,
                            source=source_name
                        )
                        items.append(item)
                        
                    except Exception as e:
                        logger.warning(f"Error parsing entry from {source_name}: {e}")
                        continue
                
                logger.info(f"Successfully fetched {len(items)} items from {source_name}")
                return items
                
            except requests.exceptions.RequestException as e:
                logger.warning(f"Request failed for {source_name} (attempt {attempt + 1}): {e}")
                if attempt < self.max_retries - 1:
                    # Exponential backoff
                    wait_time = 2 ** attempt
                    logger.info(f"Retrying in {wait_time} seconds...")
                    time.sleep(wait_time)
                else:
                    logger.error(f"Failed to fetch {source_name} after {self.max_retries} attempts")
            
            except Exception as e:
                logger.error(f"Unexpected error fetching {source_name}: {e}")
                break
        
        return []
    
    def fetch_all_feeds(self, max_items_per_feed: int = 10) -> List[RSSItem]:
        """Fetch all configured RSS feeds."""
        all_items = []
        
        for source_name, url in self.FEEDS.items():
            items = self.fetch_feed(url, source_name, max_items_per_feed)
            all_items.extend(items)
        
        logger.info(f"Total items fetched: {len(all_items)}")
        return all_items
    
    def _extract_date(self, entry) -> str:
        """Extract and normalize publication date from RSS entry."""
        # Try different date fields
        date_fields = ['published', 'updated', 'created']
        
        for field in date_fields:
            if hasattr(entry, field):
                try:
                    # Parse the date string
                    parsed_date = date_parser.parse(getattr(entry, field))
                    return parsed_date.strftime('%Y-%m-%d')
                except Exception:
                    continue
        
        # Fallback to current date
        return datetime.now().strftime('%Y-%m-%d')
    
    def _clean_html(self, text: str) -> str:
        """Remove HTML tags and clean up text."""
        if not text:
            return ""
        
        # Remove HTML tags
        clean_text = re.sub(r'<[^>]+>', '', text)
        
        # Clean up whitespace
        clean_text = re.sub(r'\s+', ' ', clean_text).strip()
        
        # Limit length
        if len(clean_text) > 200:
            clean_text = clean_text[:200] + "..."
        
        return clean_text


class RSSFilter:
    """Handles filtering and deduplication of RSS items."""
    
    def __init__(self):
        self.seen_urls: Set[str] = set()
        self.seen_titles: Set[str] = set()
    
    def filter_by_date(self, items: List[RSSItem], days: int) -> List[RSSItem]:
        """Filter items to only include those from the last N days."""
        cutoff_date = datetime.now() - timedelta(days=days)
        filtered_items = []
        
        for item in items:
            try:
                item_date = datetime.strptime(item.published, '%Y-%m-%d')
                if item_date >= cutoff_date:
                    filtered_items.append(item)
            except ValueError:
                # If date parsing fails, include the item
                logger.warning(f"Could not parse date for item: {item.title}")
                filtered_items.append(item)
        
        logger.info(f"Filtered {len(filtered_items)} items from last {days} days")
        return filtered_items
    
    def filter_by_topic(self, items: List[RSSItem], topic: str) -> List[RSSItem]:
        """Filter items that match the topic (case-insensitive)."""
        topic_lower = topic.lower()
        topic_words = topic_lower.split()
        
        filtered_items = []
        
        for item in items:
            # Check title and description for topic match
            title_lower = item.title.lower()
            desc_lower = item.description.lower()
            
            # Check if any topic word appears in title or description
            if any(word in title_lower or word in desc_lower for word in topic_words):
                filtered_items.append(item)
        
        logger.info(f"Filtered {len(filtered_items)} items matching topic '{topic}'")
        return filtered_items
    
    def deduplicate(self, items: List[RSSItem]) -> List[RSSItem]:
        """Remove duplicate items based on URL and title similarity."""
        unique_items = []
        
        for item in items:
            # Check URL duplication
            if item.link and item.link in self.seen_urls:
                continue
            
            # Check title similarity (exact match for now)
            title_normalized = item.title.lower().strip()
            if title_normalized in self.seen_titles:
                continue
            
            # Add to unique items
            unique_items.append(item)
            if item.link:
                self.seen_urls.add(item.link)
            self.seen_titles.add(title_normalized)
        
        logger.info(f"Deduplicated to {len(unique_items)} unique items")
        return unique_items


class MarkdownGenerator:
    """Generates markdown summaries from RSS items."""
    
    def generate_summary(self, items: List[RSSItem], topic: str, days: int, output_file: str):
        """Generate and write markdown summary to file."""
        # Sort items by date (newest first)
        sorted_items = sorted(items, key=lambda x: x.published, reverse=True)
        
        # Group items by date
        items_by_date = {}
        for item in sorted_items:
            date = item.published
            if date not in items_by_date:
                items_by_date[date] = []
            items_by_date[date].append(item)
        
        # Generate markdown content
        markdown_content = self._generate_markdown_content(items_by_date, topic, days)
        
        # Write to file
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(markdown_content)
        
        logger.info(f"Markdown summary written to {output_file}")
    
    def _generate_markdown_content(self, items_by_date: Dict[str, List[RSSItem]], topic: str, days: int) -> str:
        """Generate the actual markdown content."""
        lines = []
        
        # Header
        lines.append(f"# RSS Feed Summary: {topic}")
        lines.append("")
        lines.append(f"**Search Topic:** {topic}")
        lines.append(f"**Date Range:** Last {days} days")
        lines.append(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append(f"**Total Items:** {sum(len(items) for items in items_by_date.values())}")
        lines.append("")
        lines.append("---")
        lines.append("")
        
        # Items grouped by date
        for date in sorted(items_by_date.keys(), reverse=True):
            items = items_by_date[date]
            lines.append(f"## {date}")
            lines.append("")
            
            for item in items:
                lines.append(f"### {item.title}")
                lines.append(f"**Source:** {item.source}")
                if item.link:
                    lines.append(f"**Link:** [{item.link}]({item.link})")
                if item.description:
                    lines.append(f"**Summary:** {item.description}")
                lines.append("")
        
        return "\n".join(lines)


class RSSPipe:
    """Main RSS Pipe class that orchestrates the entire pipeline."""
    
    def __init__(self):
        self.fetcher = RSSFetcher()
        self.filter = RSSFilter()
        self.markdown_generator = MarkdownGenerator()
    
    def run(self, topic: str, days: int = 30, output_file: str = "summary.md", offline_mode: bool = False):
        """Run the complete RSS pipe pipeline."""
        logger.info(f"Starting RSS Pipe for topic: '{topic}', days: {days}")
        
        if offline_mode:
            items = self._load_offline_samples()
        else:
            # Fetch RSS feeds
            items = self.fetcher.fetch_all_feeds(max_items_per_feed=10)
        
        if not items:
            logger.warning("No items fetched. Exiting.")
            return
        
        # Filter by date range
        items = self.filter.filter_by_date(items, days)
        
        # Filter by topic
        items = self.filter.filter_by_topic(items, topic)
        
        # Deduplicate
        items = self.filter.deduplicate(items)
        
        if not items:
            logger.warning("No items remaining after filtering. Creating empty summary.")
            items = []
        
        # Generate markdown summary
        self.markdown_generator.generate_summary(items, topic, days, output_file)
        
        logger.info("RSS Pipe completed successfully")
    
    def _load_offline_samples(self) -> List[RSSItem]:
        """Load sample data from samples.jsonl for offline testing."""
        try:
            with open('samples.jsonl', 'r', encoding='utf-8') as f:
                items = []
                for line in f:
                    data = json.loads(line.strip())
                    item = RSSItem(**data)
                    items.append(item)
                logger.info(f"Loaded {len(items)} sample items from samples.jsonl")
                return items
        except FileNotFoundError:
            logger.warning("samples.jsonl not found, creating sample data")
            return self._create_sample_data()
        except Exception as e:
            logger.error(f"Error loading samples.jsonl: {e}")
            return self._create_sample_data()
    
    def _create_sample_data(self) -> List[RSSItem]:
        """Create sample data for offline testing."""
        sample_items = [
            RSSItem(
                title="Artificial Intelligence Breakthrough in Medical Diagnosis",
                link="https://example.com/ai-medical-1",
                description="Researchers develop new AI system for early disease detection...",
                published=datetime.now().strftime('%Y-%m-%d'),
                source="sample_feed"
            ),
            RSSItem(
                title="Climate Change Impact on Arctic Ice",
                link="https://example.com/climate-1",
                description="New study reveals accelerated ice melting in Arctic regions...",
                published=(datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d'),
                source="sample_feed"
            ),
            RSSItem(
                title="Machine Learning Advances in Natural Language Processing",
                link="https://example.com/ml-nlp-1",
                description="Latest developments in transformer models show promising results...",
                published=(datetime.now() - timedelta(days=2)).strftime('%Y-%m-%d'),
                source="sample_feed"
            )
        ]
        
        # Save sample data to samples.jsonl
        try:
            with open('samples.jsonl', 'w', encoding='utf-8') as f:
                for item in sample_items:
                    f.write(json.dumps(item.to_dict()) + '\n')
            logger.info("Created samples.jsonl with sample data")
        except Exception as e:
            logger.warning(f"Could not create samples.jsonl: {e}")
        
        return sample_items