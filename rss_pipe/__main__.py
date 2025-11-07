#!/usr/bin/env python3
"""
RSS Pipe - Main entry point for CLI usage.
Usage: python -m rss_pipe --topic "<topic>" --days 30
"""

import sys
import argparse
from .core import RSSPipe


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="RSS Pipe - Aggregate and filter RSS feeds by topic"
    )
    parser.add_argument(
        "--topic", 
        required=True, 
        help="Topic to search for in RSS feed items"
    )
    parser.add_argument(
        "--days", 
        type=int, 
        default=30, 
        help="Number of days to look back (default: 30)"
    )
    parser.add_argument(
        "--output", 
        default="summary.md", 
        help="Output file for markdown summary (default: summary.md)"
    )
    parser.add_argument(
        "--offline", 
        action="store_true", 
        help="Use offline test mode with samples.jsonl"
    )
    
    args = parser.parse_args()
    
    try:
        rss_pipe = RSSPipe()
        rss_pipe.run(
            topic=args.topic,
            days=args.days,
            output_file=args.output,
            offline_mode=args.offline
        )
        print(f"Summary written to {args.output}")
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()