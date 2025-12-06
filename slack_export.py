#!/usr/bin/env python3
"""
Slack Channel Export Script
Exports all messages from a Slack channel to markdown format.

Prerequisites:
1. Install slack_sdk: pip install slack_sdk
2. Get a Slack User Token (xoxp-...) - see instructions below
3. Set SLACK_USER_TOKEN environment variable

How to get a User Token:
========================
Option A - Quick method (Legacy Token - if available):
    1. Go to https://api.slack.com/legacy/custom-integrations/legacy-tokens
    2. Find your workspace and click "Create token"
    3. Copy the token (starts with xoxp-)

Option B - Create a Slack App with User Token Scopes:
    1. Go to https://api.slack.com/apps and click "Create New App"
    2. Choose "From scratch", name it, select your workspace
    3. Go to "OAuth & Permissions" in the sidebar
    4. Under "User Token Scopes" (NOT Bot Token Scopes), add:
       - channels:history
       - channels:read
       - users:read
       - groups:history (for private channels)
    5. Click "Install to Workspace" and authorize
    6. Copy the "User OAuth Token" (starts with xoxp-)

Option C - Browser method (extract from Slack web):
    1. Open https://cloud-native.slack.com in your browser
    2. Open Developer Tools (F12) -> Network tab
    3. Filter by "api" and look for any Slack API call
    4. In the request headers/payload, find the "token" parameter
    5. Copy the token (starts with xoxc- for session tokens)
    Note: xoxc- tokens also require a cookie value (more complex)

Usage:
    export SLACK_USER_TOKEN="xoxp-your-token-here"
    python slack_export.py
"""

import os
from datetime import datetime
from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError
from slack_sdk.http_retry.builtin_handlers import RateLimitErrorRetryHandler, ServerErrorRetryHandler

# Configuration
WORKSPACE_URL = "https://cloud-native.slack.com/"
CHANNEL_NAME = "cncf-new-contributors"
OUTPUT_FILE = "slack_export.md"

def get_slack_client():
    """Initialize Slack client with user token from environment."""
    token = os.environ.get("SLACK_USER_TOKEN")
    cookie = os.environ.get("SLACK_COOKIE")

    if not token:
        raise ValueError(
            "SLACK_USER_TOKEN environment variable not set.\n"
            "Please set it with: export SLACK_USER_TOKEN='xoxp-your-token'\n"
            "See README.md for instructions on obtaining a user token."
        )

    # Build client kwargs
    client_kwargs = {
        "token": token,
        "timeout": 30,  # 30 second timeout for requests
    }

    # xoxc- session tokens require the 'd' cookie from browser
    if token.startswith("xoxc-"):
        if not cookie:
            raise ValueError(
                "SLACK_COOKIE environment variable required for xoxc- session tokens.\n"
                "Set it with: export SLACK_COOKIE='your-d-cookie-value'\n"
                "See README.md for instructions on extracting the cookie."
            )
        client_kwargs["headers"] = {"Cookie": f"d={cookie}"}

    client = WebClient(**client_kwargs)

    # Add retry handlers for rate limits (429) and server errors (5xx)
    # RateLimitErrorRetryHandler: respects Retry-After header from Slack
    # ServerErrorRetryHandler: retries on 5xx errors with exponential backoff
    client.retry_handlers.append(RateLimitErrorRetryHandler(max_retry_count=3))
    client.retry_handlers.append(ServerErrorRetryHandler(max_retry_count=3))

    return client


def get_channel_id(client, channel_name):
    """Find channel ID by name."""
    cursor = None
    while True:
        try:
            result = client.conversations_list(
                types="public_channel,private_channel",
                limit=1000,
                cursor=cursor
            )

            for channel in result["channels"]:
                if channel["name"] == channel_name:
                    return channel["id"]

            cursor = result.get("response_metadata", {}).get("next_cursor")
            if not cursor:
                break

        except SlackApiError as e:
            print(f"Error fetching channels: {e.response['error']}")
            raise

    raise ValueError(f"Channel '{channel_name}' not found")


def get_user_info(client, user_id, user_cache):
    """Get user display name, with caching."""
    if user_id in user_cache:
        return user_cache[user_id]

    try:
        result = client.users_info(user=user_id)
        user = result["user"]
        display_name = user.get("real_name") or user.get("name") or user_id
        user_cache[user_id] = display_name
        return display_name
    except SlackApiError:
        user_cache[user_id] = user_id
        return user_id


def format_timestamp(ts):
    """Convert Slack timestamp to readable format."""
    return datetime.fromtimestamp(float(ts)).strftime("%Y-%m-%d %H:%M:%S")


def get_all_messages(client, channel_id):
    """Fetch all messages from channel, including threads."""
    messages = []
    cursor = None

    print("Fetching messages from channel...")

    while True:
        try:
            result = client.conversations_history(
                channel=channel_id,
                limit=200,
                cursor=cursor
            )

            batch = result.get("messages", [])
            messages.extend(batch)
            print(f"  Fetched {len(messages)} messages so far...")

            cursor = result.get("response_metadata", {}).get("next_cursor")
            if not cursor:
                break

        except SlackApiError as e:
            print(f"Error fetching messages: {e.response['error']}")
            raise

    # Sort by timestamp (oldest first)
    messages.sort(key=lambda m: float(m.get("ts", 0)))

    # Fetch thread replies for messages that have them
    print("Fetching thread replies...")
    for i, msg in enumerate(messages):
        if msg.get("reply_count", 0) > 0:
            thread_ts = msg.get("ts")
            try:
                replies = client.conversations_replies(
                    channel=channel_id,
                    ts=thread_ts,
                    limit=1000
                )
                # Skip first message (it's the parent), store replies
                msg["thread_replies"] = replies.get("messages", [])[1:]
            except SlackApiError as e:
                print(f"  Error fetching thread: {e.response['error']}")
                msg["thread_replies"] = []

        if (i + 1) % 50 == 0:
            print(f"  Processed {i + 1}/{len(messages)} messages for threads...")

    return messages


def format_message_to_markdown(msg, client, user_cache, indent=""):
    """Format a single message to markdown."""
    user_id = msg.get("user", "Unknown")
    user_name = get_user_info(client, user_id, user_cache) if user_id != "Unknown" else "Unknown"
    timestamp = format_timestamp(msg.get("ts", "0"))
    text = msg.get("text", "")

    # Handle bot messages
    if msg.get("subtype") == "bot_message":
        user_name = msg.get("username", "Bot")

    # Format attachments
    attachments_text = ""
    for attachment in msg.get("attachments", []):
        if attachment.get("text"):
            attachments_text += f"\n{indent}> {attachment['text']}"
        if attachment.get("title"):
            attachments_text += f"\n{indent}> **{attachment['title']}**"

    # Format files
    files_text = ""
    for file in msg.get("files", []):
        file_name = file.get("name", "file")
        file_url = file.get("url_private", file.get("permalink", ""))
        files_text += f"\n{indent}📎 [{file_name}]({file_url})"

    return f"{indent}**{user_name}** ({timestamp}):\n{indent}{text}{attachments_text}{files_text}\n"


def export_to_markdown(messages, client, output_file):
    """Export messages to markdown file."""
    user_cache = {}

    print(f"Writing {len(messages)} messages to {output_file}...")

    with open(output_file, "w", encoding="utf-8") as f:
        f.write(f"# Slack Export: #{CHANNEL_NAME}\n\n")
        f.write(f"**Workspace:** {WORKSPACE_URL}\n")
        f.write(f"**Channel:** #{CHANNEL_NAME}\n")
        f.write(f"**Export Date:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"**Total Messages:** {len(messages)}\n\n")
        f.write("---\n\n")

        current_date = None

        for msg in messages:
            # Add date headers
            msg_date = datetime.fromtimestamp(float(msg.get("ts", 0))).strftime("%Y-%m-%d")
            if msg_date != current_date:
                current_date = msg_date
                f.write(f"\n## {current_date}\n\n")

            # Write main message
            f.write(format_message_to_markdown(msg, client, user_cache))

            # Write thread replies
            thread_replies = msg.get("thread_replies", [])
            if thread_replies:
                f.write(f"\n<details>\n<summary>Thread ({len(thread_replies)} replies)</summary>\n\n")
                for reply in thread_replies:
                    f.write(format_message_to_markdown(reply, client, user_cache, indent="> "))
                f.write("\n</details>\n")

            f.write("\n---\n\n")

    print(f"Export complete! Saved to {output_file}")


def main():
    print(f"Slack Channel Export")
    print(f"=" * 50)
    print(f"Workspace: {WORKSPACE_URL}")
    print(f"Channel: #{CHANNEL_NAME}")
    print(f"Output: {OUTPUT_FILE}")
    print(f"=" * 50)

    # Initialize client
    client = get_slack_client()

    # Find channel
    print(f"\nLooking for channel #{CHANNEL_NAME}...")
    channel_id = get_channel_id(client, CHANNEL_NAME)
    print(f"Found channel ID: {channel_id}")

    # Fetch all messages
    messages = get_all_messages(client, channel_id)
    print(f"\nTotal messages fetched: {len(messages)}")

    # Export to markdown
    export_to_markdown(messages, client, OUTPUT_FILE)


if __name__ == "__main__":
    main()
