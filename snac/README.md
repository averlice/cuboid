# Cuboid for Snac2

This is a specialized version of the Cuboid bot optimized for **snac2** minimalist ActivityPub servers.

## Why a separate version?
- **Polling over Streaming**: snac2 doesn't always support Mastodon-style streaming, so this version uses optimized polling.
- **Metadata Focus**: It prioritizes ActivityPub metadata for mention detection, which is crucial for clients like wafrn or snac2's own web UI.
- **Resource Efficient**: Stripped down for the minimalist nature of snac2.

## Setup Instructions

1. **Get an API Token**:
   - Go to your snac2 instance's special token endpoint: `https://your-snac-instance.tld/oauth/x-snac-get-token`
   - Log in and copy the token provided.

2. **Configure Environment**:
   - Update the `.env` file in the parent directory with:
     ```env
     MASTODON_ACCESS_TOKEN=your_snac_token_here
     MASTODON_API_BASE_URL=https://your-snac-instance.tld
     ```

3. **Run the Bot**:
   - From the `cuboid/` root directory, run:
     ```bash
     python snac/main.py
     ```

## Features
- Full context awareness for replies.
- Handles audio messages (if configured with Cloudflare/Whisper).
- Supports owner-only commands (configured via `OWNER_HANDLES`).
