# Slack Channel Exporter

Export all messages from a Slack channel to markdown format.

## Quick Start

```bash
pip install slack_sdk
export SLACK_USER_TOKEN="xoxp-your-token-here"
python slack_export.py
```

## Getting a Token via Browser (No App Creation Required)

This method extracts your existing session token from the Slack web interface. Useful when you can't create Slack apps in the workspace.

### Step 1: Open Slack in Your Browser

1. Go to https://cloud-native.slack.com
2. Log in if prompted
3. Navigate to the **#cncf-new-contributors** channel

### Step 2: Open Developer Tools

- **Chrome/Edge**: Press `F12` or `Ctrl+Shift+I` (Windows) / `Cmd+Option+I` (Mac)
- **Firefox**: Press `F12` or `Ctrl+Shift+I` (Windows) / `Cmd+Option+I` (Mac)
- **Safari**: Enable Developer menu in Preferences → Advanced, then `Cmd+Option+I`

### Step 3: Find the Token

#### Method A: Network Tab (Recommended)

1. Click the **Network** tab in Developer Tools
2. In the filter box, type `api` or `token`
3. Perform an action in Slack (send a message, switch channels, etc.)
4. Click on any request to `edgeapi.slack.com` or `api.slack.com`
5. Look in the **Payload** or **Request** tab for a `token` parameter
6. The token will look like: `xoxc-...` or `xoxp-...`

#### Method B: Local Storage

1. Click the **Application** tab (Chrome) or **Storage** tab (Firefox)
2. Expand **Local Storage** → click on `https://app.slack.com`
3. Look for keys containing "token" or search for `xoxc`
4. Copy the token value

#### Method C: Console Command

1. Click the **Console** tab
2. Paste this command and press Enter:
   ```javascript
   JSON.parse(localStorage.getItem('localConfig_v2'))['teams'][Object.keys(JSON.parse(localStorage.getItem('localConfig_v2'))['teams'])[0]]['token']
   ```
3. Copy the returned token string

### Step 4: For `xoxc-` Tokens (Session Tokens)

Session tokens (`xoxc-`) require an additional cookie to work. You'll need both:

1. **Token**: `xoxc-...` (from steps above)
2. **Cookie**: The `d` cookie value

To get the cookie:
1. In Developer Tools, go to **Application** → **Cookies** → `https://cloud-native.slack.com`
2. Find the cookie named `d`
3. Copy its value

Then modify the script to include the cookie:

```python
# Replace the get_slack_client function with:
def get_slack_client():
    token = os.environ.get("SLACK_USER_TOKEN")
    cookie = os.environ.get("SLACK_COOKIE")

    if not token:
        raise ValueError("SLACK_USER_TOKEN not set")

    # For xoxc- tokens, we need to pass the cookie
    if token.startswith("xoxc-"):
        if not cookie:
            raise ValueError(
                "SLACK_COOKIE required for xoxc- tokens.\n"
                "Set it with: export SLACK_COOKIE='d=your-d-cookie-value'"
            )
        return WebClient(token=token, headers={"Cookie": f"d={cookie}"})

    return WebClient(token=token)
```

Run with both values:
```bash
export SLACK_USER_TOKEN="xoxc-your-token"
export SLACK_COOKIE="your-d-cookie-value"
python slack_export.py
```

## Alternative: Create a Slack App

If you have permission to install apps:

1. Go to https://api.slack.com/apps → **Create New App** → **From scratch**
2. Select the CNCF workspace
3. Go to **OAuth & Permissions**
4. Add **User Token Scopes**:
   - `channels:history`
   - `channels:read`
   - `users:read`
5. Click **Install to Workspace**
6. Copy the **User OAuth Token** (`xoxp-...`)

## Token Types Reference

| Prefix | Type | How to Get | Notes |
|--------|------|------------|-------|
| `xoxp-` | User Token | Slack App OAuth | Best option, stable |
| `xoxb-` | Bot Token | Slack App OAuth | Requires app installation |
| `xoxc-` | Session Token | Browser extraction | Requires cookie, expires |
| `xoxs-` | Legacy Token | Legacy token page | Deprecated |

## Troubleshooting

### "not_in_channel" error
Join the channel first in Slack before running the export.

### "invalid_auth" error
- Token may have expired (especially `xoxc-` tokens)
- Cookie value incorrect or missing for `xoxc-` tokens
- Try getting a fresh token

### "missing_scope" error
Your token doesn't have required permissions. Use a Slack App with proper scopes.

### "ratelimited" error
The script includes rate limiting, but if you still hit limits, increase `RATE_LIMIT_DELAY` in the script.
