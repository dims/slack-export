#!/usr/bin/env python3
"""Analyze exported Slack messages for statistics."""

import re
from collections import Counter, defaultdict
from datetime import datetime

INPUT_FILE = "slack_export.md"

def parse_messages(filepath):
    """Parse markdown file and extract message data."""
    messages = []
    current_date = None

    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()

    # Pattern for main messages: **Username** (YYYY-MM-DD HH:MM:SS):
    msg_pattern = re.compile(r'\*\*(.+?)\*\* \((\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\):\n(.+?)(?=\n---|\n<details>|\Z)', re.DOTALL)

    # Pattern for thread replies (indented with >)
    thread_pattern = re.compile(r'> \*\*(.+?)\*\* \((\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\):\n> (.+?)(?=\n> \*\*|\n</details>|\Z)', re.DOTALL)

    # Find all main messages
    for match in msg_pattern.finditer(content):
        user, timestamp, text = match.groups()
        dt = datetime.strptime(timestamp, "%Y-%m-%d %H:%M:%S")
        messages.append({
            'user': user,
            'timestamp': dt,
            'text': text.strip(),
            'is_thread': False
        })

    # Find all thread replies
    for match in thread_pattern.finditer(content):
        user, timestamp, text = match.groups()
        dt = datetime.strptime(timestamp, "%Y-%m-%d %H:%M:%S")
        messages.append({
            'user': user,
            'timestamp': dt,
            'text': text.strip().replace('\n> ', '\n'),
            'is_thread': True
        })

    return messages

def analyze_messages(messages):
    """Generate statistics from messages."""
    stats = {}

    # Basic counts
    total = len(messages)
    main_msgs = [m for m in messages if not m['is_thread']]
    thread_msgs = [m for m in messages if m['is_thread']]

    stats['total_messages'] = total
    stats['main_messages'] = len(main_msgs)
    stats['thread_replies'] = len(thread_msgs)

    # Join messages vs content messages
    join_pattern = re.compile(r'<@\w+> has joined the channel')
    join_msgs = [m for m in messages if join_pattern.search(m['text'])]
    content_msgs = [m for m in messages if not join_pattern.search(m['text'])]
    stats['join_messages'] = len(join_msgs)
    stats['content_messages'] = len(content_msgs)

    # Messages by user (excluding joins)
    user_counts = Counter(m['user'] for m in content_msgs)
    stats['top_users'] = user_counts.most_common(20)
    stats['unique_users'] = len(user_counts)

    # All users who joined
    all_users = Counter(m['user'] for m in messages)
    stats['total_unique_users'] = len(all_users)

    # Messages by month
    month_counts = Counter(m['timestamp'].strftime('%Y-%m') for m in messages)
    stats['by_month'] = sorted(month_counts.items())

    # Messages by day of week
    dow_counts = Counter(m['timestamp'].strftime('%A') for m in messages)
    day_order = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
    stats['by_day_of_week'] = [(d, dow_counts[d]) for d in day_order]

    # Messages by hour
    hour_counts = Counter(m['timestamp'].hour for m in messages)
    stats['by_hour'] = sorted(hour_counts.items())

    # Most active days
    day_counts = Counter(m['timestamp'].strftime('%Y-%m-%d') for m in messages)
    stats['most_active_days'] = day_counts.most_common(10)

    # Date range
    timestamps = [m['timestamp'] for m in messages]
    stats['first_message'] = min(timestamps)
    stats['last_message'] = max(timestamps)

    # Message lengths (content only)
    lengths = [len(m['text']) for m in content_msgs]
    stats['avg_message_length'] = sum(lengths) / len(lengths) if lengths else 0
    stats['max_message_length'] = max(lengths) if lengths else 0
    stats['min_message_length'] = min(lengths) if lengths else 0

    # Links shared
    link_pattern = re.compile(r'https?://\S+')
    msgs_with_links = [m for m in content_msgs if link_pattern.search(m['text'])]
    stats['messages_with_links'] = len(msgs_with_links)

    all_links = []
    for m in content_msgs:
        all_links.extend(link_pattern.findall(m['text']))
    stats['total_links'] = len(all_links)

    # Domain analysis
    domain_pattern = re.compile(r'https?://([^/>\s|]+)')
    domains = []
    for m in content_msgs:
        domains.extend(domain_pattern.findall(m['text']))
    domain_counts = Counter(domains)
    stats['top_domains'] = domain_counts.most_common(15)

    # Emoji usage
    emoji_pattern = re.compile(r':[\w+-]+:')
    emojis = []
    for m in messages:
        emojis.extend(emoji_pattern.findall(m['text']))
    emoji_counts = Counter(emojis)
    stats['top_emojis'] = emoji_counts.most_common(10)
    stats['total_emojis'] = len(emojis)

    # Mentions
    mention_pattern = re.compile(r'<@\w+>')
    mentions = []
    for m in content_msgs:
        mentions.extend(mention_pattern.findall(m['text']))
    stats['total_mentions'] = len(mentions)

    # Thread engagement - users who reply in threads
    thread_users = Counter(m['user'] for m in thread_msgs)
    stats['top_thread_repliers'] = thread_users.most_common(10)

    # Activity by year
    year_counts = Counter(m['timestamp'].year for m in messages)
    stats['by_year'] = sorted(year_counts.items())

    # Busiest weeks
    week_counts = Counter(m['timestamp'].strftime('%Y-W%W') for m in messages)
    stats['busiest_weeks'] = week_counts.most_common(10)

    return stats

def print_stats(stats):
    """Print formatted statistics."""
    print("=" * 60)
    print("SLACK CHANNEL STATISTICS: #cncf-new-contributors")
    print("=" * 60)

    print(f"\n📅 DATE RANGE")
    print(f"   First message: {stats['first_message'].strftime('%Y-%m-%d %H:%M')}")
    print(f"   Last message:  {stats['last_message'].strftime('%Y-%m-%d %H:%M')}")
    days_active = (stats['last_message'] - stats['first_message']).days
    print(f"   Days spanned:  {days_active} days")

    print(f"\n📊 MESSAGE COUNTS")
    print(f"   Total messages:     {stats['total_messages']:,}")
    print(f"   Main messages:      {stats['main_messages']:,}")
    print(f"   Thread replies:     {stats['thread_replies']:,}")
    print(f"   Join announcements: {stats['join_messages']:,}")
    print(f"   Content messages:   {stats['content_messages']:,}")

    print(f"\n👥 USER STATISTICS")
    print(f"   Total unique users:    {stats['total_unique_users']:,}")
    print(f"   Users with content:    {stats['unique_users']:,}")
    print(f"   Avg msgs/day:          {stats['total_messages'] / max(days_active, 1):.1f}")

    print(f"\n🏆 TOP 15 CONTRIBUTORS (by content messages)")
    for i, (user, count) in enumerate(stats['top_users'][:15], 1):
        bar = "█" * min(count // 2, 30)
        print(f"   {i:2}. {user[:25]:<25} {count:4} {bar}")

    print(f"\n📈 MESSAGES BY YEAR")
    for year, count in stats['by_year']:
        bar = "█" * (count // 20)
        print(f"   {year}: {count:4} {bar}")

    print(f"\n📅 MESSAGES BY MONTH")
    for month, count in stats['by_month']:
        bar = "█" * (count // 10)
        print(f"   {month}: {count:4} {bar}")

    print(f"\n📆 MESSAGES BY DAY OF WEEK")
    max_dow = max(c for _, c in stats['by_day_of_week'])
    for day, count in stats['by_day_of_week']:
        bar = "█" * int(count / max_dow * 30)
        print(f"   {day:<9}: {count:4} {bar}")

    print(f"\n🕐 MESSAGES BY HOUR (UTC)")
    hour_data = dict(stats['by_hour'])
    max_hour = max(hour_data.values()) if hour_data else 1
    for hour in range(24):
        count = hour_data.get(hour, 0)
        bar = "█" * int(count / max_hour * 25)
        print(f"   {hour:02}:00  {count:3} {bar}")

    print(f"\n🔥 TOP 10 MOST ACTIVE DAYS")
    for date, count in stats['most_active_days']:
        bar = "█" * (count // 2)
        print(f"   {date}: {count:3} {bar}")

    print(f"\n📅 TOP 10 BUSIEST WEEKS")
    for week, count in stats['busiest_weeks']:
        bar = "█" * (count // 3)
        print(f"   {week}: {count:3} {bar}")

    print(f"\n💬 THREAD ENGAGEMENT")
    print(f"   Thread reply count: {stats['thread_replies']:,}")
    print(f"   Top thread repliers:")
    for i, (user, count) in enumerate(stats['top_thread_repliers'][:10], 1):
        print(f"   {i:2}. {user[:25]:<25} {count:3} replies")

    print(f"\n🔗 LINK STATISTICS")
    print(f"   Messages with links: {stats['messages_with_links']:,}")
    print(f"   Total links shared:  {stats['total_links']:,}")
    print(f"\n   Top domains shared:")
    for domain, count in stats['top_domains']:
        print(f"      {domain[:40]:<40} {count:3}")

    print(f"\n📝 MESSAGE LENGTH")
    print(f"   Average length: {stats['avg_message_length']:.0f} chars")
    print(f"   Longest message: {stats['max_message_length']:,} chars")
    print(f"   Shortest message: {stats['min_message_length']} chars")

    print(f"\n😀 EMOJI USAGE")
    print(f"   Total emojis used: {stats['total_emojis']:,}")
    if stats['top_emojis']:
        print(f"   Top emojis:")
        for emoji, count in stats['top_emojis']:
            print(f"      {emoji:<20} {count:3}")

    print(f"\n📣 MENTIONS")
    print(f"   Total @mentions: {stats['total_mentions']:,}")

    print("\n" + "=" * 60)

def main():
    print("Parsing messages...")
    messages = parse_messages(INPUT_FILE)
    print(f"Found {len(messages)} messages")

    print("Analyzing...")
    stats = analyze_messages(messages)

    print_stats(stats)

if __name__ == "__main__":
    main()
